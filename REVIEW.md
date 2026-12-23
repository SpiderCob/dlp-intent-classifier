# SpiderCob Code Review Template

Shared baseline for `REVIEW.md` across SpiderCob repositories and for reviewing bot-authored PRs before merge.

## 1. Correctness and Scope
- Verify the change solves the stated problem without unrelated edits, dead code, or debug artifacts.
- Check edge cases, error handling, nil/None handling, timeouts, and concurrency safety.
- Confirm backwards compatibility for public APIs, CLI flags, config schemas, and GitHub Action inputs/outputs.

## 2. Security and Secrets (SpiderCob Standard)
- No hardcoded secrets, tokens, API keys, credentials, or real PII in code, tests, or fixtures.
- Validate untrusted inputs, file paths, shell arguments, and regexes (check for ReDoS on pattern scanners).
- Review new or updated dependencies for necessity, version pinning, and known vulnerabilities.
- Check permissions, least privilege (especially GitHub Actions `permissions:`), and safe defaults.

## 3. Tests and Verification
- New behavior and bug fixes have targeted unit/integration tests covering both happy paths and failure cases.
- Existing test suites, linters, type checks, and builds pass without skipped or weakened assertions.
- Check for false-positive or false-negative regressions on DLP/CVE/security scanning rules.

## 4. Maintainability and Documentation
- Keep functions small, clear, and consistent with repo conventions.
- Update README, setup docs, config examples, or changelogs when user-facing behavior changes.

## 5. Repo-Specific Checks
- **Labels and actions:** Keep `Context surrounding a {finding_type}: {context_text}` consistent across export, augmentation, and inference. Verify that probability indices match the saved label order and that actions match the [README](README.md): `REAL_DATA` → `BLOCK` above 0.7; `TEST_DATA` → `ALLOW` above 0.8; both → `REVIEW` at or below their thresholds; `DOCUMENTATION` → `ALLOW`; `NOISE` → `IGNORE`.
- **PostgreSQL export:** The command `python scripts/export_training_data.py` uses SSH and `docker exec` to run `psql`. Use synthetic fixtures or an explicitly authorized non-production database for PR verification. Keep the export query read-only and bounded, use least-privilege access, and keep secrets out of code and logs. If query inputs are introduced, bind values as parameters rather than interpolating them into SQL or the remote shell command.
- **Training data:** Run `python scripts/augment_training_data.py` on a fresh synthetic `training_data.csv` in the working directory; it rewrites the file and appends examples. Review rows with `REVIEW:` in `notes`, check representation of all four labels (export guidance targets at least 30 examples per class), and check that duplicated or related examples do not leak across the train/test split. Keep `training_data.csv` ignored and out of commits, and keep real PII and credentials out of fixtures, logs, and PR evidence.
- **Training and evaluation:** Install dependencies with `python -m pip install -r requirements.txt`. For pipeline changes, run `python scripts/train_intent_classifier.py` with the reviewed synthetic CSV. Training runs held-out accuracy evaluation and an inference smoke test; review both results, including whether predictions for each label still lead to the expected actions on representative synthetic examples. Check any changes to the minimum version constraints in `requirements.txt` for compatibility and reproducibility.
- **Artifacts and documentation:** Check the output at `models/intent_classifier_finetuned/`, including `training_meta.json` for the label-to-ID mapping and test accuracy. Keep `models/` ignored and check artifact size; only include generated weights in a PR as part of an intentional, documented model release. Update [MODEL_CARD.md](MODEL_CARD.md) when the model, label definitions, or reported metrics change, and keep the README consistent.
