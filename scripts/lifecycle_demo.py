"""
End-to-end lifecycle demo against the live Cognee Cloud tenant.

Runs: remember() → search() with GRAPH_COMPLETION.
Prints each lifecycle stage and the final answer.

Usage:
    python scripts/lifecycle_demo.py

WARNING: This makes real API calls and consumes tokens. Review cognee_client.py
         before running. Do NOT run this in CI.
"""

from __future__ import annotations

import logging
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from recall.cognee_client import CogneeClient

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s  %(levelname)-8s  %(name)s — %(message)s",
)

DATASET = "lifecycle_demo"

# Tiny passage to keep token spend low
TEXT = (
    "Marie Curie discovered polonium and radium. "
    "She was the first person to win Nobel Prizes in two different scientific fields."
)
QUERY = "What did Marie Curie discover?"


def _section(title: str) -> None:
    print(f"\n{'─' * 60}")
    print(f"  {title}")
    print(f"{'─' * 60}")


def main() -> None:
    client = CogneeClient()

    _section("Stage 1 of 3: remember()")
    print(f"  dataset : {DATASET!r}")
    print(f"  text    : {TEXT!r}")
    lifecycle = client.remember(TEXT, DATASET, improve=True)

    print(f"\n  add     → status={lifecycle['add'].get('status')!r}")
    if ds_id := lifecycle["add"].get("dataset_id"):
        print(f"            dataset_id={ds_id}")
    if di := lifecycle["add"].get("data_ingestion_info"):
        for entry in di:
            if ri := entry.get("run_info") or entry:
                data_id = ri.get("data_id") or (entry.get("data_id"))
                if data_id:
                    print(f"            data_id={data_id}")

    print(f"  cognify → status={lifecycle['cognify'].get('status')!r}")
    print(f"  memify  → status={lifecycle['memify'].get('status')!r}")

    _section("Stage 2 of 3: search(save_interaction=True)")
    print(f"  query       : {QUERY!r}")
    print(f"  search_type : GRAPH_COMPLETION")

    answer = client.search(
        QUERY,
        search_type="GRAPH_COMPLETION",
        datasets=[DATASET],
        save_interaction=True,
        session_id="demo-session-1",
    )

    print(f"\n  answer: {answer['answer']}")
    print(f"  raw results returned: {len(answer['results'])}")
    for i, r in enumerate(answer["results"][:3], 1):
        print(f"\n  [{i}] {r}")

    print(f"\n  last_qa_id: {client._last_qa_id!r}")

    # Surface any usage / token info the API may attach
    for key in ("usage", "tokens", "cost", "metadata"):
        if val := answer.get(key):
            print(f"\n  {key}: {val}")

    _section("Stage 3 of 3: record_feedback_for_answer('up')")
    fb = client.record_feedback_for_answer("up")
    status = fb.get("status", "submitted")
    if status == "unsupported":
        print(f"  feedback skipped — {fb.get('reason')}")
    else:
        print(f"  feedback submitted → entry_type={fb.get('entry_type')!r}  entry_id={fb.get('entry_id')!r}")

    _section("Done")


if __name__ == "__main__":
    main()
