"""
reset_demo.py -- Delete the "vegas_demo" dataset to reset the demo to a clean state.

Prompts for confirmation before deleting (deletion is permanent).

Usage:
    python scripts/reset_demo.py

After reset, re-seed with:
    python scripts/seed_demo.py
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from recall.cognee_client import CogneeClient

DATASET = "vegas_demo"


def main() -> None:
    print()
    print(f"  This will permanently delete the dataset '{DATASET}' and all its")
    print("  documents, graph nodes, and edges. This cannot be undone.")
    print()
    try:
        answer = input("  Type 'yes' to confirm deletion: ").strip().lower()
    except (EOFError, KeyboardInterrupt):
        print("\n  Cancelled.")
        sys.exit(0)

    if answer != "yes":
        print("  Cancelled.")
        sys.exit(0)

    client = CogneeClient()
    print(f"\n  Deleting '{DATASET}' ...", end=" ", flush=True)
    try:
        result = client.delete_dataset(DATASET)
    except ValueError as exc:
        print(f"FAILED\n  {exc}")
        print("  (The dataset may not exist. Check the sidebar dataset list.)")
        sys.exit(1)
    except Exception as exc:
        print(f"FAILED\n  {exc}")
        sys.exit(1)

    status = result.get("status", str(result))
    print(f"done  ({status})")
    print()
    print("  Dataset deleted. Re-seed with:")
    print("      python scripts/seed_demo.py")
    print()


if __name__ == "__main__":
    main()
