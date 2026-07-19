---
language: en
license: apache-2.0
tags:
  - setfit
  - text-classification
  - dlp
  - security
  - pii-detection
  - data-loss-prevention
pipeline_tag: text-classification
---

# spidercob/dlp-intent-classifier

A SetFit model trained to classify DLP (Data Loss Prevention) regex match findings as real sensitive data vs. false positives.

## Labels

| Label | Description | Default Action |
|---|---|---|
| `REAL_DATA` | Genuine PII, credential, or secret | BLOCK (if conf > 0.7) |
| `TEST_DATA` | Test/mock/example value | ALLOW (if conf > 0.8) |
| `DOCUMENTATION` | Regex hit inside a doc or code comment | ALLOW |
| `NOISE` | False positive or low-signal hit | IGNORE |

## Usage

```python
from setfit import SetFitModel

model = SetFitModel.from_pretrained("spidercob/dlp-intent-classifier")

text = "Context surrounding a ssn: Patient record: Maria Garcia SSN=523-89-4521"
prediction = model.predict([text])
# ['REAL_DATA']

probs = model.predict_proba([text])
# [[0.02, 0.01, 0.01, 0.96]]
```

## Input format

```
Context surrounding a {finding_type}: {context_text}
```

- `finding_type`: the DLP pattern that matched (e.g. `ssn`, `credit_card`, `aws_access_key`, `email`, `api_key`)
- `context_text`: surrounding content snippet, up to ~400 characters

## Training

- **Base model**: `sentence-transformers/all-MiniLM-L6-v2`
- **Method**: SetFit contrastive fine-tuning
- **Training examples**: 256 (production DLP findings + curated synthetic examples)
- **Test accuracy**: 90.4%
- **Training time**: ~8 minutes on Apple M-series

## Fine-tune on your own data

See [github.com/spidercob/dlp-intent-classifier](https://github.com/spidercob/dlp-intent-classifier) for the full training pipeline.
