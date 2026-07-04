"""
seed_demo.py -- Seed the "vegas_demo" dataset for the Recall demo walkthrough.

Ingests roles.md, budget.md, and itinerary.md into the "vegas_demo" dataset
using add_file, then cognifies to build the knowledge graph.

expenses.md is intentionally held back -- it is uploaded live during Beat 3
of the demo to show real-time memory formation.

Safe to re-run: Cognee deduplicates by content hash; re-uploading the same
files will produce no duplicate nodes.

Usage:
    python scripts/seed_demo.py
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from recall.cognee_client import CogneeClient

DATASET = "vegas_demo"
SEED_DIR = Path(__file__).parent.parent / "seed"

# expenses.md is held back for the live-upload beat (Beat 3)
SEED_FILES = ["roles.md", "budget.md", "itinerary.md"]

DEMO_QUESTIONS = [
    (
        "Beat 1 -- Cross-session recall",
        "Where should we look for Doug?",
        "The ROOF. The itinerary says Doug went up to the hotel roof Friday at 11 PM\n"
        "   and was never seen again. The valet confirms he went up, not toward the lobby.",
    ),
    (
        "Beat 2 -- Multi-hop across documents",
        "If the trip goes over budget, who has to pay?",
        "Stu. budget.md says the BEST MAN covers overages; roles.md says STU is the best\n"
        "   man. Two facts, two files -- graph reasoning chains them together.",
    ),
    (
        "Beat 3 BEFORE uploading expenses.md",
        "Are we over the $3,000 budget and by how much?",
        "(Expected: incomplete or hedged -- no expense figures ingested yet.)",
    ),
    (
        "Beat 3 AFTER uploading expenses.md via the sidebar",
        "Are we over the $3,000 budget and by how much?",
        "Total weekend spend: $2,400 + $900 + $1,600 = $4,900. Over by $1,900.\n"
        "   Stu pays the difference (fuses THREE documents: expenses + budget + roles).",
    ),
]


def _sep(title: str) -> None:
    print(f"\n  {'─' * 56 if False else '-' * 56}")
    print(f"  {title}")
    print(f"  {'-' * 56}")


def main() -> None:
    client = CogneeClient()

    _sep(f"Seeding dataset: {DATASET!r}")
    print(f"  Seed dir : {SEED_DIR}")
    print(f"  Files    : {SEED_FILES}")
    print()
    print("  NOTE: expenses.md is held back for Beat 3 (live upload during demo).")
    print("  NOTE: Safe to re-run -- Cognee deduplicates by content hash.")

    for filename in SEED_FILES:
        path = SEED_DIR / filename
        if not path.exists():
            print(f"\n  ERROR: {path} not found.")
            print("  Make sure you are running from the recall/ directory.")
            sys.exit(1)

        print(f"\n  add_file: {filename} ...", end=" ", flush=True)
        try:
            result = client.add_file(str(path), DATASET)
        except Exception as exc:
            print(f"FAILED\n  {exc}")
            sys.exit(1)

        ds_id = result.get("dataset_id", "?")
        di_list = result.get("data_ingestion_info") or []
        data_id = next(
            (e.get("data_id") for e in di_list if e and e.get("data_id")), "?"
        )
        print(f"ok  (dataset_id={ds_id}  data_id={data_id})")

    _sep("Cognifying vegas_demo (building knowledge graph)...")
    try:
        cog = client.cognify([DATASET])
    except Exception as exc:
        print(f"\n  cognify FAILED: {exc}")
        sys.exit(1)
    print(f"  status: {cog.get('status', cog)!r}")

    _sep("Dataset ready")
    print()
    print(f"  1. Open the Streamlit app  (streamlit run app.py)")
    print(f"  2. Select dataset  : {DATASET!r}")
    print(f"  3. Select session  : session-1")
    print()
    print("  Then walk through the beats in DEMO.md.")

    _sep("Demo questions -- copy-paste these into the chat")
    for label, question, expected in DEMO_QUESTIONS:
        print()
        print(f"  [{label}]")
        print(f"  Q: {question}")
        print(f"  A: {expected}")

    print()


if __name__ == "__main__":
    main()
