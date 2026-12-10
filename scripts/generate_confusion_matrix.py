
import os
import sys
import json
import numpy as np
import matplotlib.pyplot as plt
import sklearn_crfsuite

from sklearn.metrics import confusion_matrix, ConfusionMatrixDisplay

# --------------------------------------------------
# 1. Project paths and imports
# --------------------------------------------------

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, BASE_DIR)

from scripts.train_statistical_classifier import (
    extract_token_features,
    map_label,
    MACRO_CATEGORIES,
    CORPUS_PATH,
    SPLITS_PATH,
)

# --------------------------------------------------
# 2. Load original corpus and cross-validation splits
# --------------------------------------------------

with open(CORPUS_PATH, "r", encoding="utf-8") as f:
    corpus = json.load(f)

with open(SPLITS_PATH, "r", encoding="utf-8") as f:
    splits = json.load(f)

reports = {r["report_id"]: r for r in corpus["reports"]}

fold_name = "fold_0"
split = splits[fold_name]

print(f"Using {fold_name}")
print(f"Training documents: {len(split['train']) + len(split['val'])}")
print(f"Testing documents: {len(split['test'])}")

# --------------------------------------------------
# 3. Prepare training data (Train + Validation)
# --------------------------------------------------

train_val_rids = split["train"] + split["val"]

X_train = [
    [
        extract_token_features(reports[rid]["tokens"], i)
        for i in range(len(reports[rid]["tokens"]))
    ]
    for rid in train_val_rids
]

y_train = [
    [
        map_label(token["adjudicated_label"])
        for token in reports[rid]["tokens"]
    ]
    for rid in train_val_rids
]

# --------------------------------------------------
# 4. Train CRF using original evaluation parameters
# --------------------------------------------------

crf = sklearn_crfsuite.CRF(
    algorithm="lbfgs",
    c1=0.1,
    c2=0.01,
    max_iterations=100,
    all_possible_transitions=True,
    verbose=False
)

print("\nTraining CRF...")
crf.fit(X_train, y_train)

# --------------------------------------------------
# 5. Prepare held-out test data
# --------------------------------------------------

X_test = [
    [
        extract_token_features(reports[rid]["tokens"], i)
        for i in range(len(reports[rid]["tokens"]))
    ]
    for rid in split["test"]
]

y_test = [
    [
        map_label(token["adjudicated_label"])
        for token in reports[rid]["tokens"]
    ]
    for rid in split["test"]
]

# --------------------------------------------------
# 6. Predict and flatten token-level labels
# --------------------------------------------------

print("Predicting test labels...")
y_pred = crf.predict(X_test)

y_true_flat = [label for sequence in y_test for label in sequence]
y_pred_flat = [label for sequence in y_pred for label in sequence]

assert len(y_true_flat) == len(y_pred_flat), (
    "Mismatch between gold and predicted token counts!"
)

# --------------------------------------------------
# 7. Generate 12-class confusion matrix
# --------------------------------------------------

labels = ["O"] + list(MACRO_CATEGORIES)

cm = confusion_matrix(
    y_true_flat,
    y_pred_flat,
    labels=labels
)

# --------------------------------------------------
# 8. Plot and save
# --------------------------------------------------

fig, ax = plt.subplots(figsize=(15, 13))

display = ConfusionMatrixDisplay(
    confusion_matrix=cm,
    display_labels=labels
)

display.plot(
    ax=ax,
    cmap="Blues",
    xticks_rotation=45,
    values_format="d",
    colorbar=True
)

ax.set_title(
    "CRF Token-Level Confusion Matrix (Fold 0)",
    fontsize=16,
    pad=18
)
ax.set_xlabel("Predicted Category", fontsize=12)
ax.set_ylabel("Actual Category", fontsize=12)

plt.tight_layout()

output_dir = os.path.join(
    BASE_DIR, "research_results", "figures"
)
os.makedirs(output_dir, exist_ok=True)

output_path = os.path.join(
    output_dir, "figure_4_confusion_matrix.png"
)

plt.savefig(output_path, dpi=300, bbox_inches="tight")
plt.close()

print("\nConfusion matrix generated successfully!")
print(f"Total test tokens: {len(y_true_flat)}")
print(f"Number of classes: {len(labels)}")
print(f"Saved at: {output_path}")
