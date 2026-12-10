#!/usr/bin/env python3
"""
PULSE — IEEE Paper Terminal Reproduction & 8-Stage Pipeline Demo
Reproduces the tables and live 8-stage structured handover pipeline from:
  "PULSE: Hybrid Rule and Sequence-Labelling Extraction for Structured Nursing Handover"

Usage:
  python scripts/paper_terminal_demo.py
  python scripts/paper_terminal_demo.py --report 0
  python scripts/paper_terminal_demo.py --note "Bed 6, Ananya Sharma, 62yo..."
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from collections import Counter

import numpy as np

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, BASE_DIR)

from backend.api.fhir_builder import build_fhir_bundle
from backend.dataset.loader import dataset_loader
from backend.extraction.label_schema import CATEGORY_MAP
from backend.extraction.realtime_pipeline import run_realtime_analysis
from backend.extraction.scoring.news2_calculator import calculate_news2_tier

GOLD_DIR = os.path.join(BASE_DIR, "data", "gold_standard")
CORPUS_PATH = os.path.join(GOLD_DIR, "gold_standard_corpus.json")
HYBRID_RESULTS_PATH = os.path.join(GOLD_DIR, "hybrid_extractor_evaluation_results.json")
BASELINE_RESULTS_PATH = os.path.join(GOLD_DIR, "baseline_evaluation_results.json")
BERT_CV_PATH = os.path.join(GOLD_DIR, "clinicalbert_evaluation_results.json")
BERT_PROD_PATH = os.path.join(GOLD_DIR, "clinicalbert_production_results.json")

DISPLAY_CATEGORIES = [
    ("Demographics_Bed", "Bed"),
    ("Demographics_Name", "Name"),
    ("Demographics_Age", "Age"),
    ("Demographics_Gender", "Gender"),
    ("Demographics_Doctor", "Doctor"),
    ("Clinical_Condition", "Condition"),
    ("Clinical_Observation", "Observation"),
    ("Medication", "Medication"),
    ("Investigation_Procedure", "Investigation"),
    ("Plan_Goal", "Plan / Goal"),
    ("Care_Activity", "Care activity"),
]

DEFAULT_DEMO_NOTE = (
    "Bed 4, 68yo female day 2 post laparoscopic hemicolectomy under Dr. Hanlen. "
    "BP dropped to 85/55 mmHg, HR 112 bpm, Temp 38.6°C, SpO2 91%. "
    "Denies chest pain. Past history of hypertension. "
    "Administered IV ceftriaxone 1g BD and oral paracetamol 1g QID PRN for fever. "
    "Blood cultures and lactate pending; repeat lactate at 12 PM."
)


def _load_json(path: str):
    if not os.path.exists(path):
        return None
    with open(path, "r", encoding="utf-8") as fh:
        return json.load(fh)


def _compute_macro_weighted(fold_evals: list, model_key: str):
    macros, weighteds = [], []
    for fold in fold_evals:
        per_cls = fold[model_key]["per_class_strict"]
        f1s = [per_cls[cat]["f1"] for cat, _ in DISPLAY_CATEGORIES]
        supps = [per_cls[cat]["tp"] + per_cls[cat]["fn"] for cat, _ in DISPLAY_CATEGORIES]
        macros.append(float(np.mean(f1s)))
        total_s = sum(supps)
        weighteds.append(sum(f * s for f, s in zip(f1s, supps)) / total_s if total_s else 0.0)
    return (
        round(float(np.mean(macros)), 2),
        round(float(np.std(macros)), 2),
        round(float(np.mean(weighteds)), 2),
        round(float(np.std(weighteds)), 2),
    )


def _compute_pr_stds(fold_evals: list, model_key: str):
    ps = [fold[model_key]["strict"]["precision"] for fold in fold_evals]
    rs = [fold[model_key]["strict"]["recall"] for fold in fold_evals]
    return round(float(np.std(ps)), 2), round(float(np.std(rs)), 2)


def print_header(title: str):
    print("\n" + "=" * 86)
    print(title)
    print("=" * 86)


def print_paper_tables():
    corpus = _load_json(CORPUS_PATH)
    hybrid_res = _load_json(HYBRID_RESULTS_PATH)
    base_res = _load_json(BASELINE_RESULTS_PATH)
    bert_cv = _load_json(BERT_CV_PATH)
    bert_prod = _load_json(BERT_PROD_PATH)

    # ------------------------------------------------------------------
    # TABLE II — Dataset & Gold Standard Support
    # ------------------------------------------------------------------
    print_header("SECTION III / TABLE II — NICTA/ANU CORPUS & ADJUDICATED GOLD STANDARD")
    if corpus:
        reports = corpus.get("reports", [])
        total_tokens = sum(len(r.get("tokens", [])) for r in reports)
        total_words = sum(len(r.get("raw_text", "").split()) for r in reports)
        cat_counts = Counter()
        for r in reports:
            for sp in r.get("entity_spans", []):
                raw_lbl = sp.get("label", "")
                cat_counts[CATEGORY_MAP.get(raw_lbl, raw_lbl)] += 1
        total_spans = sum(cat_counts.values())
        print(
            f"Documents: {len(reports)} | Tokens: {total_tokens:,} | Words: {total_words:,} | "
            f"Adjudicated Spans: {total_spans:,} | Macro Categories: {len(DISPLAY_CATEGORIES)}"
        )
        print("-" * 86)
        print(f"{'Category':<20} {'Support':>8}  |  {'Category':<20} {'Support':>8}")
        print("-" * 86)
        left = DISPLAY_CATEGORIES[:6]
        right = DISPLAY_CATEGORIES[6:]
        for idx in range(len(left)):
            l_key, l_lbl = left[idx]
            l_str = f"{l_lbl:<20} {cat_counts.get(l_key, 0):>8}"
            if idx < len(right):
                r_key, r_lbl = right[idx]
                r_str = f"{r_lbl:<20} {cat_counts.get(r_key, 0):>8}"
            else:
                r_str = f"{'--':<20} {'--':>8}"
            print(f"{l_str}  |  {r_str}")

    # ------------------------------------------------------------------
    # TABLE III — 5-Fold Cross-Validation Comparison
    # ------------------------------------------------------------------
    if hybrid_res:
        print_header("SECTION VII / TABLE III — FIVE-FOLD STRICT & LENIENT SPAN RESULTS (MEAN ± SD)")
        ov = hybrid_res["model_comparison_overall"]
        folds = hybrid_res["fold_evaluations"]

        r_mac_m, r_mac_s, r_wtd_m, r_wtd_s = _compute_macro_weighted(folds, "rule_alone_metrics")
        c_mac_m, c_mac_s, c_wtd_m, c_wtd_s = _compute_macro_weighted(folds, "crf_alone_metrics")
        h_mac_m, h_mac_s, h_wtd_m, h_wtd_s = _compute_macro_weighted(folds, "hybrid_metrics")
        r_p_std, r_r_std = _compute_pr_stds(folds, "rule_alone_metrics")
        c_p_std, c_r_std = _compute_pr_stds(folds, "crf_alone_metrics")
        h_p_std, h_r_std = _compute_pr_stds(folds, "hybrid_metrics")

        lr = (base_res or {}).get("statistical_classifier_baseline", {})
        lr_s = lr.get("strict_span_metrics", {})
        lr_l = lr.get("lenient_span_metrics", {})

        print(f"{'Model':<16} {'P':>12} {'R':>12} {'Strict F1':>12} {'Macro F1':>12} {'Wtd. F1':>12} {'Lenient F1':>12}")
        print("-" * 86)

        def fmt(m, s):
            return f"{m:.2f}±{s:.2f}"

        r = ov["rule_alone"]
        print(
            f"{'Rule engine':<16} "
            f"{fmt(r['strict_span_metrics']['precision'], r_p_std):>12} "
            f"{fmt(r['strict_span_metrics']['recall'], r_r_std):>12} "
            f"{fmt(r['strict_span_metrics']['f1'], r['strict_span_metrics']['std']):>12} "
            f"{fmt(r_mac_m, r_mac_s):>12} "
            f"{fmt(r_wtd_m, r_wtd_s):>12} "
            f"{fmt(r['lenient_span_metrics']['f1'], r['lenient_span_metrics']['std']):>12}"
        )
        if lr_s:
            print(
                f"{'Logistic reg.':<16} "
                f"{fmt(lr_s['precision_mean'], lr_s['precision_std']):>12} "
                f"{fmt(lr_s['recall_mean'], lr_s['recall_std']):>12} "
                f"{fmt(lr_s['f1_mean'], lr_s['f1_std']):>12} "
                f"{'--':>12} {'--':>12} "
                f"{fmt(lr_l['f1_mean'], lr_l['f1_std']):>12}"
            )
        c = ov["crf_alone"]
        print(
            f"{'CRF':<16} "
            f"{fmt(c['strict_span_metrics']['precision'], c_p_std):>12} "
            f"{fmt(c['strict_span_metrics']['recall'], c_r_std):>12} "
            f"{fmt(c['strict_span_metrics']['f1'], c['strict_span_metrics']['std']):>12} "
            f"{fmt(c_mac_m, c_mac_s):>12} "
            f"{fmt(c_wtd_m, c_wtd_s):>12} "
            f"{fmt(c['lenient_span_metrics']['f1'], c['lenient_span_metrics']['std']):>12}"
        )
        h = ov["hybrid_extractor"]
        print(
            f"{'Hybrid (PULSE)':<16} "
            f"{fmt(h['strict_span_metrics']['precision'], h_p_std):>12} "
            f"{fmt(h['strict_span_metrics']['recall'], h_r_std):>12} "
            f"{fmt(h['strict_span_metrics']['f1'], h['strict_span_metrics']['std']):>12} "
            f"{fmt(h_mac_m, h_mac_s):>12} "
            f"{fmt(h_wtd_m, h_wtd_s):>12} "
            f"{fmt(h['lenient_span_metrics']['f1'], h['lenient_span_metrics']['std']):>12}"
        )

        total_attrs = sum(f.get("attributes_bound_count", 0) for f in folds)
        total_conflicts = sum(f.get("conflicts_resolved_count", 0) for f in folds)
        d_crf = ov["deltas_hybrid_vs_crf"]
        d_rule = ov["deltas_hybrid_vs_rule"]
        print("-" * 86)
        print(
            f"Paired t-test (Hybrid vs Rule): ΔStrict F1 = {d_rule['strict_f1_delta']:+.2f}% | "
            f"t = {d_rule['paired_t_statistic']:.3f} | p = {d_rule['p_value']:.4f} (significant={d_rule['statistically_significant']})"
        )
        print(
            f"Paired t-test (Hybrid vs CRF):  ΔStrict F1 = {d_crf['strict_f1_delta']:+.2f}% | "
            f"t = {d_crf['paired_t_statistic']:.3f} | p = {d_crf['p_value']:.4f} (significant={d_crf['statistically_significant']})"
        )
        print(
            f"Hybrid Semantic Additions: {total_attrs:,} bound clinical attributes | "
            f"{total_conflicts} auditable category conflicts | "
            f"Mean latency: Hybrid {h['latency_ms_per_doc']['mean']:.2f} ms/doc vs CRF {c['latency_ms_per_doc']['mean']:.2f} ms/doc"
        )

        # ------------------------------------------------------------------
        # TABLE IV — Per-Class Strict Results
        # ------------------------------------------------------------------
        print_header("SECTION VII-B / TABLE IV — HYBRID PER-CLASS STRICT RESULTS (5 FOLDS)")
        print(f"{'Category':<18} {'Support':>8} {'P (%)':>10} {'R (%)':>10} {'F1 (%)':>10} {'Δ vs Rule':>12}")
        print("-" * 86)
        for cat_key, cat_label in DISPLAY_CATEGORIES:
            tp = sum(f["hybrid_metrics"]["per_class_strict"][cat_key]["tp"] for f in folds)
            fp = sum(f["hybrid_metrics"]["per_class_strict"][cat_key]["fp"] for f in folds)
            fn = sum(f["hybrid_metrics"]["per_class_strict"][cat_key]["fn"] for f in folds)
            supp = tp + fn
            p = (tp / (tp + fp) * 100) if (tp + fp) else 0.0
            r_val = (tp / (tp + fn) * 100) if (tp + fn) else 0.0
            f1 = (2 * p * r_val / (p + r_val)) if (p + r_val) else 0.0

            r_tp = sum(f["rule_alone_metrics"]["per_class_strict"][cat_key]["tp"] for f in folds)
            r_fp = sum(f["rule_alone_metrics"]["per_class_strict"][cat_key]["fp"] for f in folds)
            r_fn = sum(f["rule_alone_metrics"]["per_class_strict"][cat_key]["fn"] for f in folds)
            rp = (r_tp / (r_tp + r_fp) * 100) if (r_tp + r_fp) else 0.0
            rr = (r_tp / (r_tp + r_fn) * 100) if (r_tp + r_fn) else 0.0
            rf1 = (2 * rp * rr / (rp + rr)) if (rp + rr) else 0.0
            print(f"{cat_label:<18} {supp:>8} {p:>10.2f} {r_val:>10.2f} {f1:>10.2f} {f1 - rf1:>+12.2f}")

    # ------------------------------------------------------------------
    # TABLE V — Bio-ClinicalBERT by Protocol
    # ------------------------------------------------------------------
    if bert_cv and bert_prod:
        print_header("SECTION VII-D / TABLE V — BIO-CLINICALBERT BY PROTOCOL (RECORDED CARD)")
        cv_s = bert_cv["bio_clinicalbert"]["strict_span_metrics"]
        cv_l = bert_cv["bio_clinicalbert"]["lenient_span_metrics"]
        pr_s = bert_prod["metrics"]["strict"]
        pr_l = bert_prod["metrics"]["lenient"]
        print(f"{'Protocol':<20} {'Train':<14} {'Test':<14} {'P (%)':>8} {'R (%)':>8} {'Strict F1':>10} {'Lenient F1':>11}")
        print("-" * 86)
        print(
            f"{'Five-fold CV':<20} {'80 gold':<14} {'20-21/fold':<14} "
            f"{cv_s['precision_mean']:>8.2f} {cv_s['recall_mean']:>8.2f} {cv_s['f1_mean']:>10.2f} {cv_l['f1_mean']:>11.2f}"
        )
        print(
            f"{'Production split':<20} {'240 mixed':<14} {'21 held out':<14} "
            f"{pr_s['precision']:>8.2f} {pr_s['recall']:>8.2f} {pr_s['f1']:>10.2f} {pr_l['f1']:>11.2f}"
        )


def print_pipeline_demo(note_text: str, report_label: str = "Paper Demo Note", engine: str = "hybrid"):
    print_header(f"SECTION IV-A — LIVE 8-STAGE PULSE PIPELINE EXECUTION ({report_label})")
    print(f"Input Text ({len(note_text.split())} words):\n  {note_text}")

    result = run_realtime_analysis(note_text, engine=engine)
    meta = result["model_metadata"]
    print(f"\nEngine Used: {result['engine_used']} | Total Latency: {meta['total_inference_ms']} ms")
    print(f"Timings (ms): {meta['pipeline_timings_ms']}")

    # S1
    print("\n[S1] Non-Destructive Preprocessing:")
    for ch in result.get("changes_made", [])[:5]:
        print(f"  - {ch}")
    print(f"  Preprocessed: {result['preprocessed_text']}")

    # S2-S4
    print("\n[S2-S4] Verbatim Span Entities + Assertion, Temporality & Bound Attributes:")
    ent = result["entities"]
    for p in ent.get("patient_information", []):
        print(
            f"  [Demographic] {p.get('field')}: '{p.get('value')}' "
            f"span=[{p.get('start_char')}:{p.get('end_char')}]"
        )
    for c in ent.get("conditions", []):
        print(
            f"  [Condition]   '{c.get('text')}' -> {c.get('normalized')} "
            f"span=[{c.get('start_char')}:{c.get('end_char')}] | "
            f"assertion={c.get('assertion')} | temp={c.get('temporality')}"
        )
    for s in ent.get("symptoms", []):
        print(
            f"  [Symptom]     '{s.get('text')}' -> {s.get('normalized')} "
            f"span=[{s.get('start_char')}:{s.get('end_char')}] | "
            f"assertion={s.get('assertion')} | temp={s.get('temporality')}"
        )
    for m in ent.get("medications", []):
        print(
            f"  [Medication]  '{m.get('text')}' -> {m.get('normalized')} "
            f"span=[{m.get('start_char')}:{m.get('end_char')}] | "
            f"dose={m.get('dosage')} route={m.get('route')} freq={m.get('frequency')} | "
            f"assertion={m.get('assertion')}"
        )
    for inv in ent.get("investigations", []):
        print(
            f"  [Investig.]   '{inv.get('text')}' -> {inv.get('normalized')} "
            f"span=[{inv.get('start_char')}:{inv.get('end_char')}] | "
            f"status={inv.get('investigation_status', 'Pending' if inv.get('is_planned') else 'Documented')} | "
            f"assertion={inv.get('assertion')}"
        )
    for ms in ent.get("measurements", []):
        print(
            f"  [Measurement] '{ms.get('text')}' ({ms.get('type')}) "
            f"span=[{ms.get('start_char')}:{ms.get('end_char')}]"
        )

    risks = result.get("clinical_risks", [])
    print(f"  Risk Alerts (assertion-gated): {len(risks)} fired")
    for r in risks:
        print(f"    * [{r.get('severity')}] {r.get('risk_type')} — trigger='{r.get('trigger_entity')}'")

    # S5
    print("\n[S5] Clinical Events & Temporal Expressions:")
    for ev in result.get("events", []):
        print(f"  - [{ev.get('type')}] {ev.get('event')} (time={ev.get('time')})")
    for t in result.get("temporal_information", []):
        print(f"  - Time '{t.get('expression')}' ({t.get('type')}) -> {t.get('associated_event')}")

    # S6
    print("\n[S6] Prioritised Pending Tasks & Follow-up:")
    for pt in result.get("pending_tasks", []):
        print(f"  - [{pt.get('priority')}] {pt.get('task')}")
    for fu in result.get("follow_up", []):
        print(f"  - [Follow-up] {fu.get('action')}")

    # S7
    print("\n[S7] Standardized 9-Category Handover & ISBAR:")
    sh = result["structured_handover"]
    nine_keys = [
        ("1. Patient Info", "patient_information"),
        ("2. Current Condition", "current_condition"),
        ("3. Medical History", "medical_history"),
        ("4. Meds / Treatment", "medications_treatment"),
        ("5. Investigations", "investigations"),
        ("6. Clinical Events", "clinical_events"),
        ("7. Temporal Info", "temporal_information"),
        ("8. Pending Tasks", "pending_tasks"),
        ("9. Follow-up", "follow_up"),
    ]
    for label, key in nine_keys:
        items = sh.get(key, [])
        print(f"  {label} ({len(items)}): {'; '.join(items[:2]) if items else 'Not documented'}")

    isbar = result.get("isbar", {})
    print("\n  ISBAR Summary:")
    for sec in ("identify", "situation", "background", "assessment", "recommendation"):
        vals = isbar.get(sec, [])
        print(f"    [{sec[0].upper()}] {' | '.join(vals[:3])}")

    # S8
    news2_tier = calculate_news2_tier(8)
    fhir_bundle = build_fhir_bundle(sh, report_id=report_label.replace(" ", "_"))
    print("\n[S8] Audit, NEWS2 & HL7 FHIR R4 Export:")
    print(f"  Evidence Links Generated: {len(result.get('evidence', []))}")
    print(f"  NEWS2 Tier Example (score=8): {news2_tier}")
    print(
        f"  FHIR R4 Bundle: resourceType={fhir_bundle['resourceType']} | "
        f"type={fhir_bundle['type']} | entries={len(fhir_bundle['entry'])} | "
        f"title={fhir_bundle['entry'][0]['resource']['title']}"
    )
    print("\nDisclaimer: PULSE organises handover text; it does not diagnose, prescribe, or replace clinical judgment.")


def main():
    parser = argparse.ArgumentParser(description="PULSE Paper Terminal Reproduction & 8-Stage Pipeline Demo")
    parser.add_argument("--report", type=str, default=None, help="Report ID (0-100) from NICTA corpus")
    parser.add_argument("--note", type=str, default=None, help="Custom clinical handover note text")
    parser.add_argument("--engine", type=str, default="hybrid", help="Engine: hybrid, hybrid_crf, rule")
    parser.add_argument("--skip-tables", action="store_true", help="Skip printing paper benchmark tables")
    args = parser.parse_args()

    if not args.skip_tables:
        print_paper_tables()

    if args.note:
        print_pipeline_demo(args.note, report_label="Custom Handover", engine=args.engine)
    elif args.report is not None:
        rep = dataset_loader.get_report_by_id(args.report)
        if not rep:
            print(f"Report #{args.report} not found.")
            sys.exit(1)
        print_pipeline_demo(rep["raw_text"], report_label=f"NICTA Report #{args.report}", engine=args.engine)
    else:
        print_pipeline_demo(DEFAULT_DEMO_NOTE, report_label="Paper Evaluation Sample", engine=args.engine)


if __name__ == "__main__":
    main()
