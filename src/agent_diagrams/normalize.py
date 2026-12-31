from __future__ import annotations

from dataclasses import replace

from .model import Edge, GraphData, Node


def _edge_key(edge: Edge) -> tuple[str, str, str, str]:
    return (edge.src, edge.dst, edge.rel, edge.source)


def dedupe_graph(graph: GraphData) -> GraphData:
    node_index: dict[str, Node] = {}
    for node in graph.nodes:
        if node.id not in node_index:
            node_index[node.id] = replace(node)
            continue

        # Merge sparse -> rich attrs when duplicate IDs are discovered.
        existing = node_index[node.id]
        existing.description = existing.description or node.description
        existing.attrs = {**node.attrs, **existing.attrs}
        if len(node.label) > len(existing.label):
            existing.label = node.label

    edge_index: dict[tuple[str, str, str, str], Edge] = {}
    for edge in graph.edges:
        edge_index.setdefault(_edge_key(edge), edge)

    return GraphData(
        nodes=list(node_index.values()),
        edges=list(edge_index.values()),
        metadata=graph.metadata,
    )


def graph_for_rendering(graph: GraphData) -> tuple[GraphData, list[str]]:
    """Resolve references after merging. Keep all evidence in the canonical graph."""
    ids = {node.id for node in graph.nodes}
    visible = []
    warnings = []
    for edge in graph.edges:
        if edge.src in ids and edge.dst in ids:
            visible.append(edge)
        else:
            warnings.append(
                f"{edge.source}: missing endpoint for {edge.src!r} -> {edge.dst!r} "
                f"({edge.rel}). Retained in graph JSON, omitted from diagrams."
            )
    return GraphData(graph.nodes, visible, graph.metadata), sorted(warnings)
