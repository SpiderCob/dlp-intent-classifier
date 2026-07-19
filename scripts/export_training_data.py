"""
Export production scan findings from the DB and auto-label them for intent classifier training.

Output: training_data.csv  (text, label, scan_id, type, confidence, notes)

Labels:
  REAL_DATA     - genuine PII / secret / credential
  TEST_DATA     - obvious test/mock/example value
  DOCUMENTATION - regex match inside docs / code comments / tutorials
  NOISE         - false positive, random string, low-signal hit

Run from repo root:
  python scripts/export_training_data.py
"""

import json
import csv
import re
import subprocess
import sys

# ── DB connection via SSH ────────────────────────────────────────────────────
SSH_HOST = "hetzner-spider"
DB_CONTAINER = "spider-snoop-db-1"
DB_NAME = "spider_snoop"
DB_USER = "postgres"

OUTPUT_FILE = "training_data.csv"

# ── Patterns that strongly suggest test/example data ────────────────────────
TEST_PATTERNS = re.compile(
    r"\b(test|example|sample|demo|mock|fake|dummy|placeholder|foo|bar|baz|"
    r"lorem|ipsum|changeme|password123|12345|abc123|qwerty|asdfgh|"
    r"your[-_]?key|your[-_]?secret|enter[-_]?here|replace[-_]?with|"
    r"xxxx|yyyy|zzzz|0000|1111|9999)\b",
    re.IGNORECASE,
)

# ── Patterns that suggest documentation / code comments ─────────────────────
DOC_PATTERNS = re.compile(
    r"(#\s|//\s|/\*|\*\s|^\s*\*|```|~~~|>\s|documentation|tutorial|"
    r"readme|how[-\s]?to|example[:.]|note[:.]|warning[:.]\s)",
    re.IGNORECASE,
)

# ── Known test credit card / SSN values ──────────────────────────────────────
KNOWN_TEST_VALUES = {
    "4111111111111111", "4242424242424242", "5555555555554444",
    "378282246310005",  "6011111111111117", "3530111333300000",
    "123-45-6789", "000-00-0000", "999-99-9999",
}


def run_psql(sql: str) -> str:
    cmd = [
        "ssh", SSH_HOST,
        f"docker exec {DB_CONTAINER} psql -U {DB_USER} -d {DB_NAME} -t -A -F'\t' -c \"{sql}\""
    ]
    result = subprocess.run(cmd, capture_output=True, text=True)
    if result.returncode != 0:
        print("DB ERROR:", result.stderr[:500], file=sys.stderr)
        sys.exit(1)
    return result.stdout


def auto_label(finding: dict, content: str, risk_level: str) -> tuple[str, str]:
    """
    Returns (label, note) using heuristic weak supervision.
    Human review should override any uncertain ones.
    """
    ftype     = finding.get("type", "").lower()
    severity  = finding.get("severity", "").upper()
    validated = finding.get("validated", False)
    confidence = float(finding.get("confidence") or finding.get("context_score") or 0)
    matches   = finding.get("matches", [])
    value_raw = finding.get("value", "") or ""

    # Reconstruct best guess at the actual matched text
    matched_text = ""
    for m in matches:
        if m and len(str(m)) > 4:
            matched_text = str(m)
            break
    if not matched_text:
        matched_text = value_raw

    # Known test values → TEST_DATA
    cleaned = re.sub(r"[\s\-\.\*]", "", matched_text)
    if cleaned in KNOWN_TEST_VALUES:
        return "TEST_DATA", "known test value"

    # Content contains strong test indicators → TEST_DATA
    ctx_lower = content.lower()
    if TEST_PATTERNS.search(matched_text) or TEST_PATTERNS.search(ctx_lower[:500]):
        return "TEST_DATA", "test keyword in match or context"

    # Documentation context → DOCUMENTATION
    if DOC_PATTERNS.search(content[:1000]):
        return "DOCUMENTATION", "doc/comment pattern in content"

    # Strong real-data signals
    if validated and severity in ("CRITICAL", "HIGH") and confidence >= 0.6:
        return "REAL_DATA", f"validated={validated} severity={severity} conf={confidence:.2f}"

    if risk_level in ("CRITICAL", "HIGH") and severity in ("CRITICAL", "HIGH") and confidence >= 0.5:
        return "REAL_DATA", f"risk={risk_level} severity={severity} conf={confidence:.2f}"

    # Low-confidence junk
    if confidence < 0.3 and not validated:
        return "NOISE", f"low confidence={confidence:.2f}"

    # Medium: leave for human review (label as REVIEW so you can sort/filter)
    return "REAL_DATA", f"REVIEW: risk={risk_level} severity={severity} conf={confidence:.2f} validated={validated}"


def main():
    print("Fetching scans from production DB…")

    sql = (
        "SELECT id, content, findings, risk_level FROM dlp_scans "
        "WHERE findings IS NOT NULL "
        "AND jsonb_array_length(findings::jsonb) > 0 "
        "AND status = 'COMPLETED' "
        "ORDER BY created_at DESC LIMIT 1000;"
    )

    raw = run_psql(sql)
    rows_raw = [r for r in raw.strip().split("\n") if r.strip()]
    print(f"Got {len(rows_raw)} scans with findings")

    examples = []
    skipped = 0

    for line in rows_raw:
        parts = line.split("\t", 3)
        if len(parts) < 4:
            skipped += 1
            continue
        scan_id, content, findings_raw, risk_level = parts

        try:
            findings = json.loads(findings_raw)
        except json.JSONDecodeError:
            skipped += 1
            continue

        for f in findings:
            ftype = f.get("type", "")

            # Skip dependency/CVE findings — different classifier handles those
            if f.get("cve") or ftype in ("dependency", "package"):
                continue

            # Build the training text in the exact format the classifier uses
            # "Context surrounding a {type}: {context_text}"
            # Use first 400 chars of content as context (same window the classifier sees)
            context = content[:400].strip() if content else ""
            if not context:
                skipped += 1
                continue

            text = f"Context surrounding a {ftype}: {context}"

            label, note = auto_label(f, content, risk_level)
            confidence = float(f.get("confidence") or f.get("context_score") or 0)

            examples.append({
                "text": text[:600],
                "label": label,
                "scan_id": scan_id,
                "type": ftype,
                "severity": f.get("severity", ""),
                "confidence": round(confidence, 3),
                "validated": f.get("validated", ""),
                "risk_level": risk_level,
                "notes": note,
            })

    print(f"Extracted {len(examples)} training examples ({skipped} skipped)")

    # Label distribution
    from collections import Counter
    dist = Counter(e["label"] for e in examples)
    print("\nAuto-label distribution:")
    for label, count in sorted(dist.items()):
        print(f"  {label:20s}: {count}")

    # Write CSV
    fields = ["text", "label", "scan_id", "type", "severity", "confidence", "validated", "risk_level", "notes"]
    with open(OUTPUT_FILE, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        w.writerows(examples)

    print(f"\nSaved to {OUTPUT_FILE}")
    print("\nNext steps:")
    print("  1. Open training_data.csv in Excel/Numbers/VSCode")
    print("  2. Review rows where notes starts with 'REVIEW:' — fix the label column")
    print("  3. Aim for at least 30 examples per label class")
    print("  4. Run: python scripts/train_intent_classifier.py")


if __name__ == "__main__":
    main()
