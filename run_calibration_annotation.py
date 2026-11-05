"""Calibration Blinded Annotation Tool

Annotate the calibration corpus (up to 100 records) in blinded mode:
- Raw text only, no provider output
- Three labels: PROPOSAL, NO_PROPOSAL, LOW_CONFIDENCE
- Stop when 40 examples per class reached (or corpus exhausted)
- Incremental save after each annotation
- Resume from last saved position
- Final arbitrage for LOW_CONFIDENCE cases
- Freeze gold standard by SHA-256

Target: Up to 40 examples per class for operational calibration.
"""

import hashlib
import json
import sys
from pathlib import Path

try:
    sys.stdout.reconfigure(encoding="utf-8")
except (AttributeError, ValueError):
    pass

ROOT = Path(__file__).parent
CORPUS_DIR = ROOT / "calibration_validation"
CORPUS_FILE = CORPUS_DIR / "calibration_corpus_100.jsonl"

PROGRESS_FILE = CORPUS_DIR / "calibration_annotation_progress.json"
GOLD_FILE = CORPUS_DIR / "calibration_gold_standard.jsonl"

VALID_LABELS = {"PROPOSAL", "NO_PROPOSAL", "LOW_CONFIDENCE"}
VALID_COMMANDS = {"SKIP", "QUIT", "STATUS"}

MAX_PER_CLASS = 40  # Operational calibration target


def verify_corpus_exists():
    """Verify calibration corpus exists."""
    if not CORPUS_FILE.exists():
        print(f"ERROR: Calibration corpus not found: {CORPUS_FILE}")
        print("Run: python run_calibration_collection.py first")
        sys.exit(1)

    print(f"Calibration corpus found: {CORPUS_FILE.name}")


def load_corpus():
    """Load corpus records from JSONL."""
    records = []
    with open(CORPUS_FILE, "r", encoding="utf-8") as f:
        for line in f:
            records.append(json.loads(line))
    return records


def load_progress():
    """Load annotation progress or return empty dict."""
    if not PROGRESS_FILE.exists():
        return {}
    return json.load(open(PROGRESS_FILE, "r", encoding="utf-8"))


def save_progress(progress):
    """Save annotation progress incrementally."""
    PROGRESS_FILE.write_text(
        json.dumps(progress, indent=2, ensure_ascii=False),
        encoding="utf-8"
    )


def count_class_labels(progress):
    """Count labels by class."""
    counts = {
        "PROPOSAL": 0,
        "NO_PROPOSAL": 0,
        "LOW_CONFIDENCE": 0,
        "SKIPPED": 0
    }

    for label in progress.values():
        if label in counts:
            counts[label] += 1

    return counts


def check_completion_criteria(counts):
    """Check if we've reached 40 examples for both classes."""
    proposal_count = counts.get("PROPOSAL", 0)
    no_proposal_count = counts.get("NO_PROPOSAL", 0)

    if proposal_count >= MAX_PER_CLASS and no_proposal_count >= MAX_PER_CLASS:
        return True, f"Reached target: {MAX_PER_CLASS} examples per class"

    return False, None


def display_record(record, index, total):
    """Display one record in raw text format."""
    print("\n" + "=" * 80)
    print(f"RECORD {index + 1}/{total}")
    print("=" * 80)
    print(f"Platform: {record.get('platform', 'unknown')}")
    print(f"Date:     {record.get('date', 'unknown')}")
    print(f"ID:       {record['id']}")
    print("-" * 80)

    title = record.get("title", "").strip()
    if title:
        print(f"TITLE:\n{title}\n")

    text = record.get("text", "").strip()
    if text:
        print(f"TEXT:\n{text}\n")

    if not title and not text:
        print("(No title or text content)")

    print("-" * 80)


def get_label():
    """Prompt for label with validation."""
    while True:
        label = input("\nLabel (PROPOSAL / NO_PROPOSAL / LOW_CONFIDENCE) or command (SKIP/QUIT/STATUS): ").strip().upper()

        if label in VALID_LABELS:
            return label
        elif label in VALID_COMMANDS:
            return label
        else:
            print(f"Invalid input. Valid labels: {', '.join(sorted(VALID_LABELS))}")
            print(f"Valid commands: {', '.join(sorted(VALID_COMMANDS))}")


def show_status(progress, total):
    """Show annotation progress summary with class balance."""
    counts = count_class_labels(progress)

    annotated = counts["PROPOSAL"] + counts["NO_PROPOSAL"] + counts["LOW_CONFIDENCE"]
    skipped = counts["SKIPPED"]
    remaining = total - annotated - skipped

    print("\n" + "=" * 80)
    print("CALIBRATION ANNOTATION STATUS")
    print("=" * 80)
    print(f"Annotated:      {annotated}/{total}")
    print(f"Skipped:        {skipped}")
    print(f"Remaining:      {remaining}")
    print(f"\nClass balance (target: {MAX_PER_CLASS} per class):")
    print(f"  PROPOSAL:        {counts['PROPOSAL']}/{MAX_PER_CLASS}")
    print(f"  NO_PROPOSAL:     {counts['NO_PROPOSAL']}/{MAX_PER_CLASS}")
    print(f"  LOW_CONFIDENCE:  {counts['LOW_CONFIDENCE']}")

    # Check completion
    completed, msg = check_completion_criteria(counts)
    if completed:
        print(f"\n>>> {msg} <<<")

    print("=" * 80)


def annotate_corpus():
    """Main annotation loop with early stopping."""
    print("\nCALIBRATION BLINDED ANNOTATION TOOL")
    print("=" * 80)

    verify_corpus_exists()

    records = load_corpus()
    progress = load_progress()

    print(f"\nLoaded {len(records)} records")
    print(f"Found {len(progress)} previous annotations")
    print(f"Target: Up to {MAX_PER_CLASS} examples per class")

    show_status(progress, len(records))

    for index, record in enumerate(records):
        record_id = record["id"]

        # Skip if already annotated (not skipped)
        if record_id in progress and progress[record_id] != "SKIPPED":
            continue

        # Check if we've reached target
        counts = count_class_labels(progress)
        completed, msg = check_completion_criteria(counts)
        if completed:
            print(f"\n{msg}")
            print("Stopping annotation (target reached)")
            return True

        display_record(record, index, len(records))

        label = get_label()

        if label == "QUIT":
            print("\nSaving and quitting...")
            save_progress(progress)
            show_status(progress, len(records))
            print("Progress saved. Run again to resume.")
            return False

        elif label == "STATUS":
            show_status(progress, len(records))
            # Re-display current record after status
            display_record(record, index, len(records))
            label = get_label()
            if label == "QUIT":
                save_progress(progress)
                return False

        if label == "SKIP":
            progress[record_id] = "SKIPPED"
            print("Skipped (will be shown again next run)")
        else:
            progress[record_id] = label
            print(f"Saved: {label}")

        save_progress(progress)

    print("\n" + "=" * 80)
    print("ALL RECORDS REVIEWED!")
    print("=" * 80)

    return True


def arbitrate_low_confidence(records, progress):
    """Arbitrage LOW_CONFIDENCE cases."""
    low_conf_ids = [rid for rid, label in progress.items() if label == "LOW_CONFIDENCE"]

    if not low_conf_ids:
        print("\nNo LOW_CONFIDENCE cases to arbitrate.")
        return progress

    print("\n" + "=" * 80)
    print(f"ARBITRAGE: {len(low_conf_ids)} LOW_CONFIDENCE CASES")
    print("=" * 80)
    print("Review each case and provide final label (PROPOSAL or NO_PROPOSAL only)")

    records_by_id = {r["id"]: r for r in records}

    for i, record_id in enumerate(low_conf_ids):
        record = records_by_id[record_id]

        display_record(record, i, len(low_conf_ids))
        print(f"\nCurrent label: LOW_CONFIDENCE")

        while True:
            final_label = input("\nFinal label (PROPOSAL / NO_PROPOSAL): ").strip().upper()
            if final_label in {"PROPOSAL", "NO_PROPOSAL"}:
                progress[record_id] = final_label
                save_progress(progress)
                print(f"Updated to: {final_label}")
                break
            else:
                print("Invalid. Must be PROPOSAL or NO_PROPOSAL.")

    print("\n" + "=" * 80)
    print("ARBITRAGE COMPLETE")
    print("=" * 80)

    return progress


def generate_gold_standard(records, progress):
    """Generate frozen gold standard file."""
    print("\n" + "=" * 80)
    print("GENERATING CALIBRATION GOLD STANDARD")
    print("=" * 80)

    # Count labels
    counts = count_class_labels(progress)

    print(f"\nFinal label distribution:")
    print(f"  PROPOSAL:        {counts['PROPOSAL']}")
    print(f"  NO_PROPOSAL:     {counts['NO_PROPOSAL']}")
    print(f"  LOW_CONFIDENCE:  {counts['LOW_CONFIDENCE']}")

    if counts["LOW_CONFIDENCE"] > 0:
        print(f"\nWARNING: {counts['LOW_CONFIDENCE']} LOW_CONFIDENCE cases remain!")
        print("Gold standard cannot be frozen with unresolved cases.")
        return None

    # Check if we have enough examples
    if counts["PROPOSAL"] < 20 or counts["NO_PROPOSAL"] < 20:
        print(f"\nWARNING: Insufficient examples for calibration")
        print(f"  Need at least 20 per class, have: PROPOSAL={counts['PROPOSAL']}, NO_PROPOSAL={counts['NO_PROPOSAL']}")
        proceed = input("Generate gold standard anyway? (yes/no): ").strip().lower()
        if proceed != "yes":
            print("Gold standard generation cancelled.")
            return None

    # Build gold standard
    records_by_id = {r["id"]: r for r in records}
    gold_records = []

    for record_id, label in sorted(progress.items()):
        if label == "SKIPPED":
            continue

        record = records_by_id[record_id]

        gold_entry = {
            "record_id": record_id,
            "platform": record.get("platform", "unknown"),
            "date": record.get("date", "unknown"),
            "title": record.get("title", "")[:200],  # Truncate for readability
            "text": record.get("text", "")[:500],    # Truncate for readability
            "gold_label": label
        }
        gold_records.append(gold_entry)

    # Write gold standard JSONL
    with open(GOLD_FILE, "w", encoding="utf-8") as f:
        for entry in gold_records:
            f.write(json.dumps(entry, ensure_ascii=False, sort_keys=True) + "\n")

    # Calculate SHA-256
    gold_hash = hashlib.sha256(GOLD_FILE.read_bytes()).hexdigest()

    print(f"\nCalibration gold standard written: {GOLD_FILE.name}")
    print(f"Records: {len(gold_records)}")
    print(f"  PROPOSAL: {counts['PROPOSAL']}")
    print(f"  NO_PROPOSAL: {counts['NO_PROPOSAL']}")
    print(f"SHA-256: {gold_hash}")

    return gold_hash


def main():
    # Step 1: Annotate corpus
    completed = annotate_corpus()

    if not completed:
        return

    # Step 2: Show LOW_CONFIDENCE summary
    records = load_corpus()
    progress = load_progress()

    low_conf_ids = [rid for rid, label in progress.items() if label == "LOW_CONFIDENCE"]

    if low_conf_ids:
        print("\n" + "=" * 80)
        print(f"LOW_CONFIDENCE CASES: {len(low_conf_ids)}")
        print("=" * 80)

        records_by_id = {r["id"]: r for r in records}

        for record_id in low_conf_ids:
            record = records_by_id[record_id]
            print(f"\n- {record['id']}")
            print(f"  Platform: {record.get('platform')}")
            print(f"  Title: {record.get('title', '')[:80]}")

        print("\n" + "=" * 80)

        proceed = input("\nProceed to arbitrage? (yes/no): ").strip().lower()
        if proceed == "yes":
            progress = arbitrate_low_confidence(records, progress)
        else:
            print("Arbitrage skipped. Run again to arbitrate.")
            return

    # Step 3: Generate gold standard
    gold_hash = generate_gold_standard(records, progress)

    if gold_hash:
        print("\n" + "=" * 80)
        print("CALIBRATION ANNOTATION COMPLETE")
        print("=" * 80)
        print(f"\nGold standard frozen:")
        print(f"  File: {GOLD_FILE.name}")
        print(f"  SHA-256: {gold_hash}")
        print(f"\nNext step:")
        print(f"  python run_calibration_metrics.py")


if __name__ == "__main__":
    main()
