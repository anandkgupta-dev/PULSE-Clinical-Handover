
import json
import os
import matplotlib.pyplot as plt
import numpy as np

# ==========================================
# PULSE - RESEARCH GRAPH GENERATOR
# ==========================================

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

JSON_PATH = os.path.join(
    BASE_DIR,
    "data",
    "gold_standard",
    "hybrid_extractor_evaluation_results.json"
)

OUTPUT_DIR = os.path.join(
    BASE_DIR,
    "research_results",
    "figures"
)

os.makedirs(OUTPUT_DIR, exist_ok=True)

# Load actual experimental results
with open(JSON_PATH, "r", encoding="utf-8") as file:
    results = json.load(file)

overall = results["model_comparison_overall"]
categories = results["per_class_strict_f1_comparison"]

models = ["Rule Alone", "CRF Alone", "Hybrid PULSE"]
model_keys = ["rule_alone", "crf_alone", "hybrid_extractor"]

strict_f1 = [
    overall[key]["strict_span_metrics"]["f1"]
    for key in model_keys
]

lenient_f1 = [
    overall[key]["lenient_span_metrics"]["f1"]
    for key in model_keys
]

print("=" * 60)
print("PULSE RESEARCH GRAPH GENERATION")
print("=" * 60)

print("\nLoaded experimental results:")
print("Dataset:", results["metadata"]["dataset"])
print("Documents:", results["metadata"]["total_documents"])
print("Cross-validation folds:",
      results["metadata"]["cross_validation_folds"])

# ==========================================
# FIGURE 1: OVERALL MODEL PERFORMANCE
# ==========================================

x = np.arange(len(models))
width = 0.35

fig, ax = plt.subplots(figsize=(10, 6))

bars1 = ax.bar(
    x - width / 2,
    strict_f1,
    width,
    label="Strict F1"
)

bars2 = ax.bar(
    x + width / 2,
    lenient_f1,
    width,
    label="Lenient F1"
)

ax.set_title(
    "PULSE: Overall Model Performance Comparison",
    fontsize=15,
    fontweight="bold"
)

ax.set_ylabel("F1 Score (%)")
ax.set_xlabel("Extraction Models")
ax.set_xticks(x)
ax.set_xticklabels(models)
ax.set_ylim(0, 100)
ax.legend()
ax.grid(axis="y", linestyle="--", alpha=0.4)

ax.bar_label(bars1, fmt="%.2f%%", padding=3)
ax.bar_label(bars2, fmt="%.2f%%", padding=3)

plt.tight_layout()

path1 = os.path.join(
    OUTPUT_DIR,
    "figure_1_model_performance.png"
)

plt.savefig(path1, dpi=300, bbox_inches="tight")
plt.show()
plt.close()

print("\nFigure 1 saved:", path1)


# ==========================================
# FIGURE 2: CATEGORY-WISE STRICT F1
# ==========================================

category_names = list(categories.keys())

rule_scores = [
    categories[name]["rule_f1_mean"]
    for name in category_names
]

crf_scores = [
    categories[name]["crf_f1_mean"]
    for name in category_names
]

hybrid_scores = [
    categories[name]["hybrid_f1_mean"]
    for name in category_names
]

y = np.arange(len(category_names))
height = 0.25

fig, ax = plt.subplots(figsize=(13, 8))

ax.barh(
    y - height,
    rule_scores,
    height,
    label="Rule"
)

ax.barh(
    y,
    crf_scores,
    height,
    label="CRF"
)

ax.barh(
    y + height,
    hybrid_scores,
    height,
    label="Hybrid PULSE"
)

ax.set_title(
    "PULSE: Category-Wise Strict F1 Comparison",
    fontsize=15,
    fontweight="bold"
)

ax.set_xlabel("Strict F1 Score (%)")
ax.set_ylabel("Clinical Entity Categories")

ax.set_yticks(y)
ax.set_yticklabels(category_names)

ax.set_xlim(0, 110)
ax.legend()
ax.grid(axis="x", linestyle="--", alpha=0.4)

ax.invert_yaxis()

plt.tight_layout()

path2 = os.path.join(
    OUTPUT_DIR,
    "figure_2_category_wise_f1.png"
)

plt.savefig(path2, dpi=300, bbox_inches="tight")
plt.show()
plt.close()

print("Figure 2 saved:", path2)


# ==========================================
# FIGURE 3: MODEL INFERENCE LATENCY
# ==========================================

latencies = [
    overall[key]["latency_ms_per_doc"]["mean"]
    for key in model_keys
]

fig, ax = plt.subplots(figsize=(9, 5))

bars = ax.bar(models, latencies)

ax.set_title(
    "PULSE: Average Processing Latency",
    fontsize=15,
    fontweight="bold"
)

ax.set_ylabel("Latency (milliseconds per document)")
ax.set_xlabel("Extraction Models")

ax.grid(axis="y", linestyle="--", alpha=0.4)

ax.bar_label(bars, fmt="%.2f ms", padding=4)

plt.tight_layout()

path3 = os.path.join(
    OUTPUT_DIR,
    "figure_3_model_latency.png"
)

plt.savefig(path3, dpi=300, bbox_inches="tight")
plt.show()
plt.close()

# ==========================================
# FINAL SUMMARY
# ==========================================

print("\n" + "=" * 60)
print("ALL RESEARCH GRAPHS GENERATED SUCCESSFULLY")
print("=" * 60)

print("\nOverall Strict F1:")
for model, score in zip(models, strict_f1):
    print(f"{model}: {score:.2f}%")

print("\nOverall Lenient F1:")
for model, score in zip(models, lenient_f1):
    print(f"{model}: {score:.2f}%")

print("\nGenerated files:")
print("1.", path1)
print("2.", path2)
print("3.", path3)

print("\nOutput directory:", OUTPUT_DIR)
