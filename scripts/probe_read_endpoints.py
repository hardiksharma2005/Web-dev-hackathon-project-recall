"""
probe_read_endpoints.py - Read-only live-tenant verification.

Probes list_datasets, the JSON graph endpoint, and the HTML visualize endpoint
against the "lifecycle_demo" dataset.  Run with the .venv Python; no writes.

Usage:
    python scripts/probe_read_endpoints.py
"""

from __future__ import annotations

import json
import sys
import textwrap
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from recall.cognee_client import CogneeClient

DATASET = "lifecycle_demo"
SEP = "-" * 70


def section(title: str) -> None:
    print(f"\n{SEP}")
    print(f"  {title}")
    print(SEP)


def pretty(obj: object, indent: int = 2) -> str:
    try:
        return json.dumps(obj, indent=indent, default=str)
    except Exception:
        return str(obj)


def main() -> None:
    client = CogneeClient()

    # ------------------------------------------------------------------ #
    # 1. list_datasets()                                                   #
    # ------------------------------------------------------------------ #
    section("1. list_datasets() - raw response + normalized list")

    raw_datasets = client._json("GET", "/api/v1/datasets/")
    print(f"\n  [raw response type]  {type(raw_datasets).__name__}")
    print(f"\n  [raw response]\n{pretty(raw_datasets)}")

    normalized = client.list_datasets()
    print(f"\n  [normalized list - {len(normalized)} dataset(s)]")
    for ds in normalized:
        print(f"\n    dataset object keys: {list(ds.keys())}")
        print(f"    {pretty(ds)}")

    # Resolve "lifecycle_demo" -> UUID
    ds_id: str | None = None
    for ds in normalized:
        if ds.get("name") == DATASET:
            ds_id = ds.get("id")
            break

    if not ds_id:
        print(f"\n  WARNING: dataset {DATASET!r} not found - skipping graph probes.")
        print("  Datasets present:", [ds.get("name") for ds in normalized])
        return

    print(f"\n  Resolved {DATASET!r} -> UUID: {ds_id}")

    # ------------------------------------------------------------------ #
    # 2a. GET /api/v1/datasets/{id}/graph  (JSON graph endpoint)          #
    # ------------------------------------------------------------------ #
    section(f"2a. GET /api/v1/datasets/{{id}}/graph  (our visualize() target)")

    resp = client._request("GET", f"/api/v1/datasets/{ds_id}/graph")
    ct = resp.headers.get("Content-Type", "")
    print(f"\n  HTTP status   : {resp.status_code}")
    print(f"  Content-Type  : {ct}")

    if "json" in ct.lower():
        body = resp.json()
        print(f"  Body type     : JSON")
        print(f"  Top-level keys: {list(body.keys()) if isinstance(body, dict) else type(body).__name__}")

        nodes = body.get("nodes", [])
        edges = body.get("edges", [])
        print(f"\n  nodes count   : {len(nodes)}")
        print(f"  edges count   : {len(edges)}")

        if nodes:
            print(f"\n  [sample node - field names: {list(nodes[0].keys())}]")
            print(f"  {pretty(nodes[0])}")
        else:
            print("\n  (no nodes returned)")

        if edges:
            print(f"\n  [sample edge - field names: {list(edges[0].keys())}]")
            print(f"  {pretty(edges[0])}")
        else:
            print("\n  (no edges returned)")

        if len(nodes) > 1:
            print(f"\n  [all node field names seen across sample]")
            all_keys: set[str] = set()
            for n in nodes[:20]:
                all_keys.update(n.keys())
            print(f"  {sorted(all_keys)}")
    else:
        print(f"  Body type     : non-JSON")
        print(f"  First 500 chars:\n  {resp.text[:500]}")

    # ------------------------------------------------------------------ #
    # 2b. GET /api/v1/visualize?dataset_id=<uuid>  (HTML endpoint)        #
    # ------------------------------------------------------------------ #
    section(f"2b. GET /api/v1/visualize?dataset_id=<uuid>  (HTML endpoint)")

    resp_html = client._request(
        "GET", "/api/v1/visualize", params={"dataset_id": ds_id}
    )
    ct_html = resp_html.headers.get("Content-Type", "")
    print(f"\n  HTTP status   : {resp_html.status_code}")
    print(f"  Content-Type  : {ct_html}")

    if "json" in ct_html.lower():
        body_html = resp_html.json()
        print(f"  Body type     : JSON (unexpected)")
        print(f"  Top-level keys: {list(body_html.keys()) if isinstance(body_html, dict) else type(body_html).__name__}")
        print(f"  {pretty(body_html)[:500]}")
    elif "html" in ct_html.lower() or resp_html.text.lstrip().startswith("<!"):
        print(f"  Body type     : HTML  ({len(resp_html.text)} chars total)")
        print(f"\n  [first 500 chars]")
        print(textwrap.indent(resp_html.text[:500], "  "))
    else:
        print(f"  Body type     : other")
        print(f"  First 500 chars:\n  {resp_html.text[:500]}")

    # ------------------------------------------------------------------ #
    # 2c. client.visualize() wrapper result                                #
    # ------------------------------------------------------------------ #
    section("2c. client.visualize(['lifecycle_demo']) - wrapper output")

    viz = client.visualize([DATASET])
    print(f"\n  Top-level keys: {list(viz.keys())}")
    ds_result = viz.get(DATASET, {})
    print(f"\n  viz[{DATASET!r}] type     : {type(ds_result).__name__}")
    print(f"  viz[{DATASET!r}] top keys : {list(ds_result.keys()) if isinstance(ds_result, dict) else 'n/a'}")
    nodes_w = ds_result.get("nodes", [])
    edges_w = ds_result.get("edges", [])
    print(f"  nodes count   : {len(nodes_w)}")
    print(f"  edges count   : {len(edges_w)}")

    section("Done - no writes were performed")


if __name__ == "__main__":
    main()
