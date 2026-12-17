"""Cluster facility primitives (endpoint components) into facility instances."""

from __future__ import annotations

from typing import Any

import networkx as nx

from config import Stage2Config
from endpoint_connect import connected_primitive_components
from utils.entity_json import layer_matches_patterns


def summarize_members(members: list[dict]) -> dict[str, Any]:
    blocks = sorted(
        {
            str(m["block_name"])
            for m in members
            if m.get("entity_type") == "INSERT" and m.get("block_name")
        }
    )
    xs = [float(m["x"]) for m in members if m.get("x") is not None]
    ys = [float(m["y"]) for m in members if m.get("y") is not None]
    cx = sum(xs) / len(xs) if xs else None
    cy = sum(ys) / len(ys) if ys else None
    return {"block_names": blocks, "x": cx, "y": cy}


def build_facility_graph(
    primitives_graph: nx.Graph,
    cfg: Stage2Config,
) -> nx.Graph:
    median_h = float(
        primitives_graph.graph.get("median_char_height") or cfg.fallback_char_height
    )
    med_fac = primitives_graph.graph.get("median_facility_size")

    graph = nx.Graph()
    graph.graph.update(
        {
            "graph_name": "facility_graph",
            "stem": primitives_graph.graph.get("stem"),
            "source_dxf": primitives_graph.graph.get("source_dxf"),
            "facility_layers": list(cfg.facility_layers),
            "median_char_height": median_h,
            "median_facility_size": med_fac,
            "endpoint_join_tol": primitives_graph.graph.get("endpoint_join_tol"),
            "cluster_mode": "endpoint_components",
            "stage2_config": cfg.to_json(),
        }
    )

    for nid, data in primitives_graph.nodes(data=True):
        if data.get("node_kind") != "primitive":
            continue
        if not layer_matches_patterns(data.get("layer"), cfg.facility_layers):
            continue
        graph.add_node(str(nid), **dict(data))

    for u, v, edata in primitives_graph.edges(data=True):
        if u not in graph or v not in graph:
            continue
        kind = edata.get("edge_kind")
        if kind in {"endpoint-join", "orphan-near"}:
            graph.add_edge(u, v, **dict(edata))

    clusters = connected_primitive_components(
        graph, layer_patterns=cfg.facility_layers
    )
    expanded: list[list[dict]] = []
    for members in clusters:
        if len(members) > cfg.max_cluster_members:
            for m in members:
                expanded.append([m])
        else:
            expanded.append(members)
    clusters = expanded

    for idx, members in enumerate(clusters):
        summary = summarize_members(members)
        fid = f"facility_{idx:04d}"
        member_ids = [str(m["id"]) for m in members]
        graph.add_node(
            fid,
            node_kind="facility",
            member_ids=member_ids,
            block_names=list(summary.get("block_names") or []),
            x=summary.get("x"),
            y=summary.get("y"),
        )
        for mid in member_ids:
            if mid in graph:
                graph.nodes[mid]["facility_id"] = fid
                graph.add_edge(fid, mid, edge_kind="member", edge_kinds=["member"])

    graph.graph["facility_summary"] = {"facility_count": len(clusters)}
    return graph
