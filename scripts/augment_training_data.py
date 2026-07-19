"""
Augment training_data.csv with synthetic examples for thin label classes.

Run after export_training_data.py:
  python scripts/augment_training_data.py
"""

import csv
import os

CSV_FILE = "training_data.csv"

# ── Synthetic examples for thin/missing classes ───────────────────────────────
# These are realistic examples of what the DLP engine actually sees in practice.

SYNTHETIC = [
    # ── DOCUMENTATION ────────────────────────────────────────────────────────
    ("DOCUMENTATION", "credit_card",
     "Context surrounding a credit_card: # Example: charge_card('4111111111111111', amount) — replace with real card in production"),
    ("DOCUMENTATION", "ssn",
     "Context surrounding a ssn: /* Test SSN: 123-45-6789 (use a real SSN from the applicant form) */"),
    ("DOCUMENTATION", "api_key",
     "Context surrounding a api_key: # Set OPENAI_API_KEY=sk-xxxx in your .env file before running"),
    ("DOCUMENTATION", "email",
     "Context surrounding a email: // Send confirmation to user@example.com (replace with actual user email)"),
    ("DOCUMENTATION", "aws_access_key",
     "Context surrounding a aws_access_key: README: set AWS_ACCESS_KEY_ID=AKIAIOSFODNN7EXAMPLE in your shell"),
    ("DOCUMENTATION", "password",
     "Context surrounding a password: Tutorial step 3: enter your password (default is 'changeme123' for local dev)"),
    ("DOCUMENTATION", "credit_card",
     "Context surrounding a credit_card: Stripe test cards: 4242424242424242 (Visa), 5555555555554444 (Mastercard)"),
    ("DOCUMENTATION", "ssn",
     "Context surrounding a ssn: Sample data for unit tests: SSN=999-99-9999, DOB=01/01/1980"),
    ("DOCUMENTATION", "ip_address",
     "Context surrounding a ip_address: # Default dev server: http://127.0.0.1:8000 — change in production.ini"),
    ("DOCUMENTATION", "phone",
     "Context surrounding a phone: Customer support: call 555-123-4567 (sample number for demo mode)"),
    ("DOCUMENTATION", "aws_secret_key",
     "Context surrounding a aws_secret_key: # Example in docs: secret=wJalrXUtnFEMI/K7MDENG/bPxRfiCYEXAMPLEKEY"),
    ("DOCUMENTATION", "email",
     "Context surrounding a email: > Note: replace admin@example.com with your org's admin address"),
    ("DOCUMENTATION", "api_key",
     "Context surrounding a api_key: stripe.api_key = 'sk_test_YOUR_KEY_HERE'  # test mode only, replace before deploy"),
    ("DOCUMENTATION", "credit_card",
     "Context surrounding a credit_card: PayPal sandbox card: 4032035728966684, exp 01/2028, cvv 737"),

    # ── TEST_DATA ─────────────────────────────────────────────────────────────
    ("TEST_DATA", "ssn",
     "Context surrounding a ssn: SSN 123-45-6789 used in automated test fixture — not a real person"),
    ("TEST_DATA", "credit_card",
     "Context surrounding a credit_card: test payment with card 4111111111111111 succeeded in sandbox"),
    ("TEST_DATA", "email",
     "Context surrounding a email: pytest fixture creates user testuser@example.com with role=admin"),
    ("TEST_DATA", "aws_access_key",
     "Context surrounding a aws_access_key: mock AWS client with key AKIAIOSFODNN7EXAMPLE in unit test"),
    ("TEST_DATA", "password",
     "Context surrounding a password: factory_boy default password=password123 for test users"),
    ("TEST_DATA", "api_key",
     "Context surrounding a api_key: integration test sets X-API-Key: test_key_abc123 in request headers"),
    ("TEST_DATA", "phone",
     "Context surrounding a phone: dummy phone number 555-0100 used in form validation tests"),
    ("TEST_DATA", "credit_card",
     "Context surrounding a credit_card: Stripe test: 4000000000000002 triggers card_declined error"),
    ("TEST_DATA", "ip_address",
     "Context surrounding a ip_address: test environment bound to 127.0.0.1:5000, not reachable externally"),
    ("TEST_DATA", "ssn",
     "Context surrounding a ssn: seed data: John Doe, SSN 999-99-9999, DOB 1980-01-01 for onboarding demo"),

    # ── NOISE ─────────────────────────────────────────────────────────────────
    ("NOISE", "url",
     "Context surrounding a url: file path /usr/local/lib/python3.11/site-packages/requests/__init__.py"),
    ("NOISE", "ip_address",
     "Context surrounding a ip_address: nginx upstream server 10.0.0.1:8080 in docker-compose network"),
    ("NOISE", "SECRET",
     "Context surrounding a SECRET: Code Scan Report for ../../app/test_marker.py Total Findings: 1 [MEDIUM]"),
    ("NOISE", "email",
     "Context surrounding a email: git config user.email in .gitconfig not a shared credential"),
    ("NOISE", "phone",
     "Context surrounding a phone: version string 3.11.4 matched phone pattern incorrectly"),
    ("NOISE", "credit_card",
     "Context surrounding a credit_card: product ID 4111000000000000 in inventory database catalog"),
    ("NOISE", "url",
     "Context surrounding a url: import path from '../../../components/layout/Sidebar' in React source"),
    ("NOISE", "ip_address",
     "Context surrounding a ip_address: localhost 127.0.0.1 in dev server startup log"),
    ("NOISE", "SECRET",
     "Context surrounding a SECRET: variable name MY_APP_SECRET_WIDGET has no actual secret value"),
    ("NOISE", "api_key",
     "Context surrounding a api_key: environment variable placeholder API_KEY=<your_key_here> in .env.example"),

    # ── REAL_DATA (extra high-quality examples) ────────────────────────────────
    ("REAL_DATA", "ssn",
     "Context surrounding a ssn: Patient record: Name=Maria Garcia SSN=523-89-4521 DOB=1975-03-12 Insurance=Aetna"),
    ("REAL_DATA", "credit_card",
     "Context surrounding a credit_card: Transaction log: card 4532015112830366 charged $1,250.00 on 2024-03-15"),
    ("REAL_DATA", "aws_access_key",
     "Context surrounding a aws_access_key: AKIA4EXAMPLE9REALKEY123 found in committed .env file main branch"),
    ("REAL_DATA", "email",
     "Context surrounding a email: HR export: john.smith@acmecorp.com, salary=95000, manager=jane.doe@acmecorp.com"),
    ("REAL_DATA", "password",
     "Context surrounding a password: db connection string postgres://admin:Sup3rS3cr3t!@prod-db.internal:5432/app"),
    ("REAL_DATA", "api_key",
     "Context surrounding a api_key: Bearer eyJhbGciOiJSUzI1NiJ9.eyJzdWIiOiJ1c2VyXzEyMzQ1In0 in production log"),
    ("REAL_DATA", "phone",
     "Context surrounding a phone: CRM export: customer Sarah Johnson, mobile +1-415-555-9821, CC on file"),
    ("REAL_DATA", "ssn",
     "Context surrounding a ssn: I-9 form employee section: Alejandro Rivera SSN 421-76-3890 start date 2024-01-08"),
    ("REAL_DATA", "aws_secret_key",
     "Context surrounding a aws_secret_key: wJalrXUtnFEMI/REAL/KEY/bPxRfiCYEXAMPLEKEYhere in terraform.tfstate"),
    ("REAL_DATA", "credit_card",
     "Context surrounding a credit_card: cardholder: Robert Chen, PAN: 5425233430109903, exp: 09/26, CVV: 815"),
]


def main():
    if not os.path.exists(CSV_FILE):
        print(f"ERROR: {CSV_FILE} not found. Run export_training_data.py first.")
        return

    existing = []
    with open(CSV_FILE, newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        fieldnames = reader.fieldnames
        for row in reader:
            existing.append(row)

    # Fix the mislabeled pentest XSS rows (were tagged DOCUMENTATION, are actually TEST_DATA)
    fixed = 0
    for row in existing:
        if row["label"] == "DOCUMENTATION" and "XSS" in row["text"]:
            row["label"] = "TEST_DATA"
            row["notes"] = "relabeled: pentest payload, not documentation"
            fixed += 1

    # Append synthetic rows
    new_rows = []
    for label, ftype, text in SYNTHETIC:
        new_rows.append({
            "text": text,
            "label": label,
            "scan_id": "synthetic",
            "type": ftype,
            "severity": "",
            "confidence": "",
            "validated": "",
            "risk_level": "",
            "notes": "synthetic augmentation",
        })

    all_rows = existing + new_rows

    with open(CSV_FILE, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(all_rows)

    from collections import Counter
    dist = Counter(r["label"] for r in all_rows)
    print(f"Fixed {fixed} mislabeled rows, added {len(new_rows)} synthetic examples")
    print(f"Total: {len(all_rows)} examples")
    print("\nFinal distribution:")
    for label in ["REAL_DATA", "TEST_DATA", "DOCUMENTATION", "NOISE"]:
        print(f"  {label:20s}: {dist.get(label, 0)}")


if __name__ == "__main__":
    main()
