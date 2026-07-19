"""
Fine-tune the DLP intent classifier using SetFit.

SetFit works well with small labeled datasets (30-100 per class).
Training runs on CPU in ~10-20 minutes.

Prerequisites:
  pip install setfit datasets

Run from repo root after reviewing training_data.csv:
  python scripts/train_intent_classifier.py

Output: models/intent_classifier_finetuned/
"""

import os
import sys
import pandas as pd
from collections import Counter

TRAINING_CSV = "training_data.csv"
MODEL_OUTPUT  = "models/intent_classifier_finetuned"
BASE_MODEL    = "sentence-transformers/all-MiniLM-L6-v2"  # same model already in prod

LABELS = ["REAL_DATA", "TEST_DATA", "DOCUMENTATION", "NOISE"]
LABEL2ID = {l: i for i, l in enumerate(LABELS)}
MIN_EXAMPLES_PER_CLASS = 10

# ── Check dependencies ────────────────────────────────────────────────────────
try:
    from setfit import SetFitModel, Trainer, TrainingArguments
    from datasets import Dataset
except ImportError:
    print("ERROR: SetFit not installed. Run:\n  pip install setfit datasets")
    sys.exit(1)


def load_and_validate(csv_path: str) -> pd.DataFrame:
    df = pd.read_csv(csv_path)
    print(f"Loaded {len(df)} rows from {csv_path}")

    # Keep only valid labels, skip REVIEW rows
    df = df[df["label"].isin(LABELS)].copy()
    print(f"After filtering to known labels: {len(df)} rows")

    dist = Counter(df["label"])
    print("\nLabel distribution:")
    for label in LABELS:
        count = dist.get(label, 0)
        bar = "█" * min(count, 50)
        warn = " *** LOW ***" if count < MIN_EXAMPLES_PER_CLASS else ""
        print(f"  {label:20s}: {count:4d}  {bar}{warn}")

    # Warn if any class has too few examples
    low_classes = [l for l in LABELS if dist.get(l, 0) < MIN_EXAMPLES_PER_CLASS]
    if low_classes:
        print(f"\nWARNING: Low examples for: {low_classes}")
        print("You can still train but accuracy may be poor for those classes.")
        resp = input("Continue anyway? [y/N]: ").strip().lower()
        if resp != "y":
            sys.exit(0)

    return df


def build_datasets(df: pd.DataFrame):
    df = df[["text", "label"]].copy()
    df["label"] = df["label"].map(LABEL2ID)
    df = df.dropna()

    # Stratified train/test split (80/20)
    train_parts, test_parts = [], []
    for label_id in LABEL2ID.values():
        subset = df[df["label"] == label_id].sample(frac=1, random_state=42)
        split = max(1, int(len(subset) * 0.8))
        train_parts.append(subset.iloc[:split])
        test_parts.append(subset.iloc[split:])

    train_df = pd.concat(train_parts).sample(frac=1, random_state=42)
    test_df  = pd.concat(test_parts).sample(frac=1, random_state=42)

    print(f"\nTrain: {len(train_df)} examples | Test: {len(test_df)} examples")

    train_ds = Dataset.from_pandas(train_df.reset_index(drop=True))
    test_ds  = Dataset.from_pandas(test_df.reset_index(drop=True))
    return train_ds, test_ds


def train(train_ds, test_ds):
    print(f"\nLoading base model: {BASE_MODEL}")
    model = SetFitModel.from_pretrained(BASE_MODEL, labels=LABELS)

    args = TrainingArguments(
        num_epochs=3,          # contrastive fine-tuning epochs
        batch_size=16,
        num_iterations=20,     # sentence pairs per example for contrastive learning
        evaluation_strategy="epoch",
        save_strategy="epoch",
        load_best_model_at_end=True,
    )

    trainer = Trainer(
        model=model,
        args=args,
        train_dataset=train_ds,
        eval_dataset=test_ds,
        metric="accuracy",
    )

    print("\nStarting training (this takes 10-20 min on CPU)…")
    trainer.train()

    print("\nEvaluating on test set…")
    metrics = trainer.evaluate()
    print(f"Accuracy: {metrics.get('accuracy', 'N/A'):.4f}")

    return model, metrics


def save_model(model, metrics):
    os.makedirs(MODEL_OUTPUT, exist_ok=True)
    model.save_pretrained(MODEL_OUTPUT)
    print(f"\nModel saved to: {MODEL_OUTPUT}/")

    # Save metadata alongside model
    import json
    meta = {
        "base_model": BASE_MODEL,
        "labels": LABELS,
        "label2id": LABEL2ID,
        "test_accuracy": metrics.get("accuracy"),
    }
    with open(os.path.join(MODEL_OUTPUT, "training_meta.json"), "w") as f:
        json.dump(meta, f, indent=2)
    print("Metadata saved to training_meta.json")


def smoke_test(model):
    test_cases = [
        ("ssn",            "John's SSN is 523-89-4521, please verify before processing payment"),
        ("aws_access_key", "AKIAIOSFODNN7EXAMPLE is the test key in our docs"),
        ("email",          "# Example: send to user@example.com in your code"),
        ("credit_card",    "4111111111111111 is a standard Stripe test card number"),
        ("api_key",        "Authorization: Bearer sk-proj-aB3xY9...real key rotated immediately"),
    ]
    print("\nSmoke test:")
    for ftype, ctx in test_cases:
        text = f"Context surrounding a {ftype}: {ctx}"
        pred = model.predict([text])[0]
        probs = model.predict_proba([text])[0]
        conf = max(probs)
        print(f"  [{ftype:15s}] → {pred:15s} ({conf:.2f})  '{ctx[:60]}'")


def main():
    if not os.path.exists(TRAINING_CSV):
        print(f"ERROR: {TRAINING_CSV} not found. Run export_training_data.py first.")
        sys.exit(1)

    df = load_and_validate(TRAINING_CSV)
    train_ds, test_ds = build_datasets(df)
    model, metrics = train(train_ds, test_ds)
    save_model(model, metrics)
    smoke_test(model)

    print("\nDone! Next step:")
    print(f"  rsync -az {MODEL_OUTPUT}/ root@hetzner-spider:/root/spider-snoop/{MODEL_OUTPUT}/")
    print("  ssh hetzner-spider 'cd /root/spider-snoop && docker compose restart api'")


if __name__ == "__main__":
    main()
