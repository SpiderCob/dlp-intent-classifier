# DLP Intent Classifier

A fine-tuned [SetFit](https://github.com/huggingface/setfit) model that classifies whether a DLP regex match represents **real sensitive data** or a false positive.

Built for [Spidercob](https://spidercob.com) — an enterprise Data Loss Prevention (DLP) platform.

## What it does

DLP scanners generate a lot of noise. A regex for SSN patterns might fire on version strings, product IDs, or test fixtures just as readily as on a real Social Security Number. This classifier sits downstream of pattern matching and decides:

| Label | Meaning | Action |
|---|---|---|
| `REAL_DATA` | Genuine PII, credential, or secret | BLOCK |
| `TEST_DATA` | Test/mock/example value (e.g. `4111111111111111`) | ALLOW |
| `DOCUMENTATION` | Regex hit inside a doc comment or tutorial | ALLOW |
| `NOISE` | False positive, random match, low-signal hit | IGNORE |

## Quick start

```python
from setfit import SetFitModel

model = SetFitModel.from_pretrained("spidercob/dlp-intent-classifier")

examples = [
    "Context surrounding a ssn: Patient record: Name=Maria Garcia SSN=523-89-4521 DOB=1975-03-12",
    "Context surrounding a credit_card: Stripe test cards: 4242424242424242 (Visa), 5555555555554444 (Mastercard)",
    "Context surrounding a aws_access_key: README: set AWS_ACCESS_KEY_ID=AKIAIOSFODNN7EXAMPLE in your shell",
    "Context surrounding a api_key: Bearer eyJhbGciOiJSUzI1NiJ9.eyJzdWIiOiJ1c2VyXzEyMzQ1In0 in production log",
]

predictions = model.predict(examples)
# ['REAL_DATA', 'TEST_DATA', 'DOCUMENTATION', 'REAL_DATA']

probs = model.predict_proba(examples)
# [[0.03, 0.01, 0.02, 0.94], [0.01, 0.96, 0.02, 0.01], ...]
```

## Input format

The model expects text in this format (same as the DLP engine produces):

```
Context surrounding a {finding_type}: {context_text}
```

Where `finding_type` is the pattern that fired (e.g. `ssn`, `aws_access_key`, `credit_card`, `email`, `api_key`) and `context_text` is a snippet of the surrounding content (up to ~400 characters).

## Model details

| Property | Value |
|---|---|
| Base model | `sentence-transformers/all-MiniLM-L6-v2` |
| Training method | SetFit (contrastive fine-tuning + logistic head) |
| Labels | `REAL_DATA`, `TEST_DATA`, `DOCUMENTATION`, `NOISE` |
| Training examples | 256 (real production findings + curated synthetics) |
| Test accuracy | **90.4%** |
| Training time | ~8 min on Apple M-series (CPU/MPS) |

## Fine-tune on your own data

The included scripts let you export your own DLP scan findings and retrain:

```bash
git clone https://github.com/spidercob/dlp-intent-classifier
cd dlp-intent-classifier
pip install setfit datasets pandas

# 1. Export findings from your DB (edit SSH/DB config in the script)
python scripts/export_training_data.py

# 2. Augment with synthetic examples for thin classes
python scripts/augment_training_data.py

# 3. Review training_data.csv — fix any rows marked "REVIEW:" in the notes column

# 4. Train
python scripts/train_intent_classifier.py
# → saves model to models/intent_classifier_finetuned/
```

**Important:** Do not commit `training_data.csv` — it contains text extracted from your scans and may contain PII fragments. It is in `.gitignore`.

## Inference in production

```python
from setfit import SetFitModel

LABELS = ["REAL_DATA", "TEST_DATA", "DOCUMENTATION", "NOISE"]

class DLPIntentClassifier:
    def __init__(self, model_path="spidercob/dlp-intent-classifier"):
        self.model = SetFitModel.from_pretrained(model_path)

    def classify(self, finding_type: str, context: str) -> dict:
        text = f"Context surrounding a {finding_type}: {context}"
        probs = self.model.predict_proba([text])[0]
        idx = int(probs.argmax())
        label = LABELS[idx]
        confidence = float(probs[idx])

        if label == "REAL_DATA":
            action = "BLOCK" if confidence > 0.7 else "REVIEW"
        elif label == "TEST_DATA":
            action = "ALLOW" if confidence > 0.8 else "REVIEW"
        elif label == "DOCUMENTATION":
            action = "ALLOW"
        else:
            action = "IGNORE"

        return {"label": label, "confidence": round(confidence, 4), "action": action}


clf = DLPIntentClassifier()
result = clf.classify("ssn", "Employee record: John Smith SSN 421-76-3890 hired 2024-01-08")
# {'label': 'REAL_DATA', 'confidence': 0.93, 'action': 'BLOCK'}
```

## Requirements

```
setfit>=1.1.0
sentence-transformers>=2.2.0
datasets>=2.0.0
pandas>=1.3.0
```

## License

Apache 2.0 — see [LICENSE](LICENSE).

Built with [SetFit](https://github.com/huggingface/setfit) by Hugging Face & Intel Labs.
