"""Phase 4.6 Blinded Human Gold-Labeling Tool

Annotate the frozen primary corpus (120 records) in blinded mode:
- Raw text only, no provider output, no scores, no suggestions
- Three labels: PROPOSAL, NO_PROPOSAL, LOW_CONFIDENCE
- Incremental save after each annotation
- Resume from last saved position
- Final arbitrage for LOW_CONFIDENCE cases
- Freeze gold standard by SHA-256

Corpus: phase46_primary_corpus_120.jsonl
SHA-256: 7a98c6ac0756944f8f7e383a4f5ea2a0e1130c574a4db3d5b90d9555fcb2fad6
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
CORPUS_DIR = ROOT / "phase46_natural_validation"
CORPUS_FILE = CORPUS_DIR / "phase46_primary_corpus_120.jsonl"
EXPECTED_CORPUS_HASH = "7a98c6ac0756944f8f7e383a4f5ea2a0e1130c574a4db3d5b90d9555fcb2fad6"

PROGRESS_FILE = CORPUS_DIR / "annotation_progress.json"
GOLD_FILE = CORPUS_DIR / "phase46_primary_gold_standard.jsonl"

VALID_LABELS = {"PROPOSAL", "NO_PROPOSAL", "LOW_CONFIDENCE"}
VALID_COMMANDS = {"SKIP", "QUIT", "STATUS"}


def verify_corpus_integrity():
    """Verify we're annotating the correct frozen corpus."""
    if not CORPUS_FILE.exists():
        print(f"ERROR: Corpus file not found: {CORPUS_FILE}")
        sys.exit(1)

    content = CORPUS_FILE.read_bytes()
    actual_hash = hashlib.sha256(content).hexdigest()

    if actual_hash != EXPECTED_CORPUS_HASH:
        print(f"ERROR: Corpus SHA-256 mismatch!")
        print(f"  Expected: {EXPECTED_CORPUS_HASH}")
        print(f"  Actual:   {actual_hash}")
        print("  Cannot annotate modified corpus.")
        sys.exit(1)

    print(f"Corpus integrity verified: {EXPECTED_CORPUS_HASH[:16]}...")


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
    """Show annotation progress summary."""
    annotated = sum(1 for label in progress.values() if label != "SKIPPED")
    skipped = sum(1 for label in progress.values() if label == "SKIPPED")
    remaining = total - annotated - skipped

    proposal = sum(1 for label in progress.values() if label == "PROPOSAL")
    no_proposal = sum(1 for label in progress.values() if label == "NO_PROPOSAL")
    low_conf = sum(1 for label in progress.values() if label == "LOW_CONFIDENCE")

    print("\n" + "=" * 80)
    print("ANNOTATION STATUS")
    print("=" * 80)
    print(f"Annotated:      {annotated}/{total}")
    print(f"Skipped:        {skipped}")
    print(f"Remaining:      {remaining}")
    print(f"\nLabel breakdown:")
    print(f"  PROPOSAL:        {proposal}")
    print(f"  NO_PROPOSAL:     {no_proposal}")
    print(f"  LOW_CONFIDENCE:  {low_conf}")
    print("=" * 80)


def annotate_corpus():
    """Main annotation loop."""
    print("\nPHASE 4.6 BLINDED ANNOTATION TOOL")
    print("=" * 80)

    verify_corpus_integrity()

    records = load_corpus()
    progress = load_progress()

    print(f"\nLoaded {len(records)} records")
    print(f"Found {len(progress)} previous annotations")

    show_status(progress, len(records))

    for index, record in enumerate(records):
        record_id = record["id"]

        # Skip if already annotated (not skipped)
        if record_id in progress and progress[record_id] != "SKIPPED":
            continue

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
    print("ALL RECORDS ANNOTATED!")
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
    print("GENERATING GOLD STANDARD")
    print("=" * 80)

    # Count labels
    proposal = sum(1 for label in progress.values() if label == "PROPOSAL")
    no_proposal = sum(1 for label in progress.values() if label == "NO_PROPOSAL")
    low_conf = sum(1 for label in progress.values() if label == "LOW_CONFIDENCE")

    print(f"\nFinal label distribution:")
    print(f"  PROPOSAL:        {proposal}")
    print(f"  NO_PROPOSAL:     {no_proposal}")
    print(f"  LOW_CONFIDENCE:  {low_conf}")

    if low_conf > 0:
        print(f"\nWARNING: {low_conf} LOW_CONFIDENCE cases remain!")
        print("Gold standard cannot be frozen with unresolved cases.")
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

    print(f"\nGold standard written: {GOLD_FILE.name}")
    print(f"Records: {len(gold_records)}")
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
        print("ANNOTATION COMPLETE")
        print("=" * 80)
        print(f"\nGold standard frozen:")
        print(f"  File: {GOLD_FILE.name}")
        print(f"  SHA-256: {gold_hash}")
        print(f"\nAdd to SHA256SUMS.txt:")
        print(f"{gold_hash}  ./phase46_natural_validation/{GOLD_FILE.name}")


if __name__ == "__main__":
    main()
