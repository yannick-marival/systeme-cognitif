"""Calibration Metrics Computation

Compute precision, recall, F1 per class on the calibration gold standard.

Operational threshold: precision >= 0.60 per class.

Usage:
  python run_calibration_metrics.py --provider-results <path>

Provider results format (JSONL):
  {"record_id": "...", "decision": "PROPOSAL|NO_PROPOSAL", ...}
"""

import argparse
import hashlib
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

try:
    sys.stdout.reconfigure(encoding="utf-8")
except (AttributeError, ValueError):
    pass

ROOT = Path(__file__).parent
CORPUS_DIR = ROOT / "calibration_validation"
GOLD_FILE = CORPUS_DIR / "calibration_gold_standard.jsonl"

OPERATIONAL_PRECISION_THRESHOLD = 0.60


def load_gold_standard():
    """Load gold-labeled examples."""
    if not GOLD_FILE.exists():
        print(f"ERROR: Gold standard not found: {GOLD_FILE}")
        print("Run: python run_calibration_annotation.py first")
        sys.exit(1)

    gold = {}
    with open(GOLD_FILE, "r", encoding="utf-8") as f:
        for line in f:
            entry = json.loads(line)
            gold[entry["record_id"]] = entry["gold_label"]

    return gold


def load_provider_results(results_path: Path):
    """Load provider results (JSONL format)."""
    if not results_path.exists():
        print(f"ERROR: Provider results not found: {results_path}")
        sys.exit(1)

    results = {}
    with open(results_path, "r", encoding="utf-8") as f:
        for line in f:
            result = json.loads(line)
            record_id = result.get("record_id")
            decision = result.get("decision")

            if not record_id or decision not in {"PROPOSAL", "NO_PROPOSAL"}:
                print(f"WARNING: Invalid provider result: {result}")
                continue

            results[record_id] = decision

    return results


def compute_confusion_matrix(gold, predictions, positive_class="PROPOSAL"):
    """Compute confusion matrix for a binary classification."""
    tp = fp = fn = tn = 0

    for record_id, gold_label in gold.items():
        pred_label = predictions.get(record_id)

        if pred_label is None:
            print(f"WARNING: Missing prediction for {record_id}")
            continue

        is_gold_positive = (gold_label == positive_class)
        is_pred_positive = (pred_label == positive_class)

        if is_gold_positive and is_pred_positive:
            tp += 1
        elif not is_gold_positive and is_pred_positive:
            fp += 1
        elif is_gold_positive and not is_pred_positive:
            fn += 1
        else:
            tn += 1

    return {"tp": tp, "fp": fp, "fn": fn, "tn": tn}


def compute_metrics(confusion):
    """Compute precision, recall, F1, specificity, accuracy."""
    tp = confusion["tp"]
    fp = confusion["fp"]
    fn = confusion["fn"]
    tn = confusion["tn"]

    precision = tp / (tp + fp) if (tp + fp) > 0 else 0.0
    recall = tp / (tp + fn) if (tp + fn) > 0 else 0.0
    f1 = 2 * precision * recall / (precision + recall) if (precision + recall) > 0 else 0.0

    specificity = tn / (tn + fp) if (tn + fp) > 0 else 0.0
    accuracy = (tp + tn) / (tp + tn + fp + fn) if (tp + tn + fp + fn) > 0 else 0.0

    return {
        "precision": precision,
        "recall": recall,
        "f1": f1,
        "specificity": specificity,
        "accuracy": accuracy,
        "support": tp + fn  # Total positive examples in gold
    }


def print_metrics_report(gold, predictions):
    """Print comprehensive metrics report."""
    print("\n" + "=" * 80)
    print("CALIBRATION METRICS REPORT")
    print("=" * 80)

    # Overall counts
    total = len(gold)
    evaluated = sum(1 for rid in gold if rid in predictions)
    missing = total - evaluated

    print(f"\nCoverage:")
    print(f"  Total gold examples:     {total}")
    print(f"  Evaluated:               {evaluated}")
    print(f"  Missing predictions:     {missing}")

    if missing > 0:
        print(f"\n  WARNING: {missing} examples missing from predictions")

    # Gold distribution
    gold_counts = Counter(gold.values())
    print(f"\nGold label distribution:")
    for label in sorted(gold_counts.keys()):
        print(f"  {label:20s} {gold_counts[label]:4d}")

    # Prediction distribution
    pred_counts = Counter(predictions.values())
    print(f"\nPrediction distribution:")
    for label in sorted(pred_counts.keys()):
        print(f"  {label:20s} {pred_counts[label]:4d}")

    # Per-class metrics
    print("\n" + "-" * 80)
    print("PER-CLASS METRICS")
    print("-" * 80)

    results = {}

    for class_label in ["PROPOSAL", "NO_PROPOSAL"]:
        print(f"\nClass: {class_label}")
        print("-" * 40)

        confusion = compute_confusion_matrix(gold, predictions, positive_class=class_label)
        metrics = compute_metrics(confusion)

        print(f"  True Positives:    {confusion['tp']:4d}")
        print(f"  False Positives:   {confusion['fp']:4d}")
        print(f"  True Negatives:    {confusion['tn']:4d}")
        print(f"  False Negatives:   {confusion['fn']:4d}")
        print(f"  Support:           {metrics['support']:4d}")
        print()
        print(f"  Precision:         {metrics['precision']:.4f}")
        print(f"  Recall:            {metrics['recall']:.4f}")
        print(f"  F1:                {metrics['f1']:.4f}")
        print(f"  Specificity:       {metrics['specificity']:.4f}")

        # Operational threshold check
        meets_threshold = metrics['precision'] >= OPERATIONAL_PRECISION_THRESHOLD
        status = "PASS" if meets_threshold else "FAIL"
        print(f"\n  Operational Gate (precision >= {OPERATIONAL_PRECISION_THRESHOLD:.2f}): {status}")

        results[class_label] = {
            "confusion": confusion,
            "metrics": metrics,
            "meets_threshold": meets_threshold
        }

    # Overall verdict
    print("\n" + "=" * 80)
    print("OPERATIONAL VERDICT")
    print("=" * 80)

    all_pass = all(r["meets_threshold"] for r in results.values())

    if all_pass:
        print("\n>>> CALIBRATION PASS <<<")
        print(f"\nAll classes meet operational threshold (precision >= {OPERATIONAL_PRECISION_THRESHOLD:.2f})")
        print("System is suitable for human-in-loop suggestion workflow.")
    else:
        print("\n>>> CALIBRATION FAIL <<<")
        print(f"\nOne or more classes below operational threshold (precision >= {OPERATIONAL_PRECISION_THRESHOLD:.2f})")
        failing_classes = [c for c, r in results.items() if not r["meets_threshold"]]
        print(f"Failing classes: {', '.join(failing_classes)}")
        print("\nRecommendation: Improve provider quality before deploying to suggestion workflow.")

    print("=" * 80)

    # Detailed accuracy breakdown
    overall_accuracy = sum(1 for rid, gold_label in gold.items()
                          if predictions.get(rid) == gold_label) / evaluated if evaluated > 0 else 0.0
    print(f"\nOverall Accuracy: {overall_accuracy:.4f}")

    return results


def write_metrics_json(results, gold, predictions, output_path: Path):
    """Write metrics to JSON file."""
    metrics_doc = {
        "calibration_type": "OPERATIONAL_PRECISION_THRESHOLD",
        "threshold": OPERATIONAL_PRECISION_THRESHOLD,
        "total_gold_examples": len(gold),
        "evaluated_examples": sum(1 for rid in gold if rid in predictions),
        "gold_distribution": dict(Counter(gold.values())),
        "prediction_distribution": dict(Counter(predictions.values())),
        "per_class_metrics": {}
    }

    for class_label, result in results.items():
        metrics_doc["per_class_metrics"][class_label] = {
            "confusion_matrix": result["confusion"],
            "precision": result["metrics"]["precision"],
            "recall": result["metrics"]["recall"],
            "f1": result["metrics"]["f1"],
            "specificity": result["metrics"]["specificity"],
            "accuracy": result["metrics"]["accuracy"],
            "support": result["metrics"]["support"],
            "meets_threshold": result["meets_threshold"]
        }

    # Overall verdict
    all_pass = all(r["meets_threshold"] for r in results.values())
    metrics_doc["verdict"] = "PASS" if all_pass else "FAIL"

    # Overall accuracy
    overall_accuracy = sum(1 for rid, gold_label in gold.items()
                          if predictions.get(rid) == gold_label) / len(gold) if len(gold) > 0 else 0.0
    metrics_doc["overall_accuracy"] = overall_accuracy

    # Write
    content = json.dumps(metrics_doc, indent=2, ensure_ascii=False)
    output_path.write_text(content, encoding="utf-8")

    # Hash
    metrics_hash = hashlib.sha256(content.encode("utf-8")).hexdigest()
    print(f"\nMetrics written to: {output_path.name}")
    print(f"SHA-256: {metrics_hash}")

    return metrics_hash


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--provider-results",
        type=Path,
        required=True,
        help="Path to provider results JSONL file"
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=CORPUS_DIR / "calibration_metrics.json",
        help="Output metrics JSON file"
    )
    args = parser.parse_args(argv)

    # Load data
    gold = load_gold_standard()
    predictions = load_provider_results(args.provider_results)

    # Compute and print metrics
    results = print_metrics_report(gold, predictions)

    # Write JSON
    write_metrics_json(results, gold, predictions, args.output)

    # Exit code
    all_pass = all(r["meets_threshold"] for r in results.values())
    return 0 if all_pass else 1


if __name__ == "__main__":
    sys.exit(main())
