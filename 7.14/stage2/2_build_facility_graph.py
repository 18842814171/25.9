"""Script 2: facility_primitives_graph → facility_graph."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

_DIR = Path(__file__).resolve().parent
if str(_DIR) not in sys.path:
    sys.path.insert(0, str(_DIR))

from cluster_facilities import build_facility_graph
from config import (
    add_stage2_cli_args,
    facility_graph_json,
    facility_graph_pkl,
    facility_primitives_graph_pkl,
    resolve_stage2_config,
)
from graph_io import load_graph, save_graph


def main() -> None:
    parser = argparse.ArgumentParser(description="Cluster facilities into instances")
    add_stage2_cli_args(parser)
    parser.add_argument(
        "--output-dir",
        type=str,
        default="",
        help="override product directory (default: stage2/output)",
    )
    parser.add_argument(
        "--primitives-pkl",
        type=str,
        default="",
        help="override facility_primitives_graph.pkl",
    )
    args = parser.parse_args()
    out = args.output_dir or None

    primitives = load_graph(
        Path(args.primitives_pkl)
        if args.primitives_pkl
        else facility_primitives_graph_pkl(args.stem, out)
    )
    cfg = resolve_stage2_config(
        export_cfg=args.export_cfg or None,
        graph_meta=primitives.graph,
    )
    graph = build_facility_graph(primitives, cfg)

    out_pkl = facility_graph_pkl(args.stem, out)
    out_json = facility_graph_json(args.stem, out)
    save_graph(graph, out_pkl, out_json)

    summary = graph.graph.get("facility_summary") or {}
    print(f"stem: {args.stem}")
    print(f"facility_layers: {cfg.facility_layers}")
    print(f"output: {out_pkl}")
    print(f"facilities: {summary.get('facility_count')}")


if __name__ == "__main__":
    main()
