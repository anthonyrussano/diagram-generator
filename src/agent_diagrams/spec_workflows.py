from __future__ import annotations

import json
import warnings
from collections import defaultdict
from pathlib import Path
from typing import Any

import yaml

from .icon_catalog import resolve_spec_icon
from .renderers.diagrams_renderer import (
    DEFAULT_LABEL_WIDTH,
    _inline_svg_image_refs,
    detailed_node,
    icon_file,
    load_icon_factory,
    wrap_graphviz_label,
)

try:
    from diagrams import Cluster, Diagram, Node
    from diagrams.generic.blank import Blank

    DIAGRAMS_IMPORT_ERROR = None
except Exception as exc:  # pragma: no cover - environment dependent
    Cluster = Diagram = Node = Blank = None
    DIAGRAMS_IMPORT_ERROR = exc


DEFAULT_GRAPH_ATTR = {
    "splines": "spline",
    "ranksep": "1.0",
    "nodesep": "0.75",
    "pad": "0.4",
    "labelloc": "t",
    "labeljust": "c",
    "fontname": "Sans-Serif",
    "fontsize": "13",
}

DEFAULT_NODE_ATTR = {
    "fontname": "Sans-Serif",
    "fontsize": "11",
    "shape": "box",
    "style": "rounded,filled",
    "fillcolor": "#ffffff",
    "margin": "0.12,0.08",
}

PLAIN_NODE_ATTR = {
    "fixedsize": "false",
    "labelloc": "c",
    "width": "1.4",
    "height": "0.6",
}

DEFAULT_EDGE_ATTR = {
    "fontname": "Sans-Serif",
    "fontsize": "10",
}

STATUS_STYLES: dict[str, dict[str, str]] = {
    "running": {"fontcolor": "#1a7f37", "color": "#1a7f37"},
    "healthy": {"fontcolor": "#1a7f37", "color": "#1a7f37"},
    "degraded": {"fontcolor": "#b45309", "color": "#b45309"},
    "failed": {"fontcolor": "#b91c1c", "color": "#b91c1c"},
    "crashloop": {"fontcolor": "#b91c1c", "color": "#b91c1c"},
    "error": {"fontcolor": "#b91c1c", "color": "#b91c1c"},
    "scaled-down": {"fontcolor": "#526674", "color": "#526674"},
    "pending": {"fontcolor": "#6b7280", "color": "#6b7280"},
    "unknown": {"fontcolor": "#6b7280", "color": "#6b7280"},
}


def require_diagrams() -> None:
    if DIAGRAMS_IMPORT_ERROR is not None:
        raise RuntimeError(
            "The 'diagrams' package is required to render spec diagrams. "
            f"Install it first (original import error: {DIAGRAMS_IMPORT_ERROR})."
        )


def load_data_file(path: Path) -> dict[str, Any]:
    raw = path.read_text(encoding="utf-8")
    if path.suffix.lower() in {".yaml", ".yml"}:
        data = yaml.safe_load(raw)
    else:
        try:
            data = json.loads(raw)
        except json.JSONDecodeError:
            data = yaml.safe_load(raw)

    if not isinstance(data, dict):
        raise ValueError("Spec must be a JSON/YAML object.")
    return data


def normalize_state_spec(spec: dict[str, Any], state: str | None = None) -> dict[str, Any]:
    if "states" in spec:
        if not isinstance(spec["states"], dict) or not spec["states"]:
            raise ValueError("Spec 'states' must be a nonempty object.")
        states = spec["states"]
        if state:
            if state not in states:
                raise ValueError(f"State '{state}' not found. Available: {', '.join(states.keys())}")
            selected = states[state]
        elif "current" in states:
            selected = states["current"]
        else:
            selected = next(iter(states.values()))

        if not isinstance(selected, dict):
            raise ValueError("State definition must be an object.")

        merged = {k: v for k, v in spec.items() if k != "states"}
        merged.update(selected)
        return merged

    if state:
        raise ValueError("State requested, but spec has no 'states' section.")
    return spec


def _validate_mapping(value: Any, location: str) -> None:
    if not isinstance(value, dict):
        raise ValueError(f"'{location}' must be an object.")


def _graphviz_attrs(value: dict, location: str) -> dict[str, str]:
    """YAML often supplies numeric dimensions and boolean layout switches."""
    _validate_mapping(value, location)
    result = {}
    for key, item in value.items():
        if not isinstance(key, str) or not isinstance(item, (int, float, str)):
            raise ValueError(f"{location}.{key} must have a string key and a scalar value.")
        result[key] = str(item).lower() if isinstance(item, bool) else str(item)
    return result


def _validate_collection(spec: dict[str, Any], key: str) -> list[dict[str, Any]]:
    value = spec.get(key, [])
    if not isinstance(value, list):
        raise ValueError(f"'{key}' must be a list.")
    for index, item in enumerate(value):
        _validate_mapping(item, f"{key}[{index}]")
    return value


def _validate_cluster_hierarchy(clusters: list[dict[str, Any]]) -> None:
    cluster_by_id = {cluster["id"]: cluster for cluster in clusters}
    visiting: set[str] = set()
    visited: set[str] = set()

    def visit(cluster_id: str) -> None:
        if cluster_id in visited:
            return
        if cluster_id in visiting:
            raise ValueError(f"Cluster hierarchy contains a cycle at '{cluster_id}'.")

        visiting.add(cluster_id)
        parent = cluster_by_id[cluster_id].get("parent")
        if parent:
            if parent not in cluster_by_id:
                raise ValueError(f"Cluster '{cluster_id}' references unknown parent cluster '{parent}'.")
            visit(parent)
        visiting.remove(cluster_id)
        visited.add(cluster_id)

    for cluster_id in cluster_by_id:
        visit(cluster_id)


def _validate_layout(options: dict, location: str) -> None:
    if options.get("icon_layout", "above") not in ("above", "left"):
        raise ValueError(f"{location} icon_layout must be 'above' or 'left'.")
    for key in ("wrap_width", "icon_size"):
        if key in options and (type(options[key]) is not int or options[key] < 1):
            raise ValueError(f"{location} {key} must be a positive integer.")


def validate_spec(spec: dict[str, Any]) -> None:
    nodes = _validate_collection(spec, "nodes")
    edges = _validate_collection(spec, "edges")
    clusters = _validate_collection(spec, "clusters")

    direction = spec.get("direction")
    if direction is not None and direction not in {"TB", "LR", "BT", "RL"}:
        raise ValueError("'direction' must be one of: TB, LR, BT, RL.")

    for key in ("graph_attr", "node_attr", "edge_attr"):
        if key in spec:
            _graphviz_attrs(spec[key], key)

    if spec.get("edge_attr", {}).get("dir", "forward") not in ("forward", "back", "none", "both"):
        raise ValueError("Invalid edge_attr.dir. Use forward, back, none or both.")
    _validate_layout(spec, "Spec")
    node_ids: set[str] = set()
    render_ids: set[str] = set()
    for index, node in enumerate(nodes):
        node_id = node.get("id")
        if not isinstance(node_id, str) or not node_id.strip():
            raise ValueError("Every node must include 'id'.")
        if node_id in node_ids:
            raise ValueError(f"Duplicate node id: '{node_id}'.")
        node_ids.add(node_id)
        _validate_layout(node, f"Node '{node_id}'")
        if "description" in node and not isinstance(node["description"], str):
            raise ValueError(f"Node '{node_id}' description must be a string.")
        if "icon" in node:
            icon = node["icon"]
            if not isinstance(icon, str) or not icon.strip():
                raise ValueError(f"Node '{node_id}' icon must be a nonempty string.")
            if DIAGRAMS_IMPORT_ERROR is not None:
                warnings.warn(
                    "Icon verification skipped. Use the repository container or install "
                    "the render extra to check icon names and assets.", stacklevel=2
                )
            else:
                ref = resolve_spec_icon(icon)
                if not ref:
                    raise ValueError(f"Node '{node_id}' references unknown icon '{icon}'.")
                icon_file(ref)
        if "attrs" in node:
            _graphviz_attrs(node["attrs"], f"node '{node_id}' attrs")
        render_id = node.get("attrs", {}).get("nodeid", f"dg_{index}")
        if not isinstance(render_id, str) or not render_id:
            raise ValueError(f"Node '{node_id}' attrs.nodeid must be a nonempty string.")
        if render_id in render_ids:
            raise ValueError(f"Duplicate Graphviz nodeid: {render_id}")
        render_ids.add(render_id)

    cluster_ids: set[str] = set()
    for cluster in clusters:
        cluster_id = cluster.get("id")
        if not isinstance(cluster_id, str) or not cluster_id.strip():
            raise ValueError("Every cluster must include 'id'.")
        if cluster_id in cluster_ids:
            raise ValueError(f"Duplicate cluster id: '{cluster_id}'.")
        cluster_ids.add(cluster_id)
        parent = cluster.get("parent")
        if parent is not None and (not isinstance(parent, str) or not parent.strip()):
            raise ValueError(f"Cluster '{cluster_id}' parent must be a non-empty string.")
        if "graph_attr" in cluster:
            _graphviz_attrs(cluster["graph_attr"], f"cluster '{cluster_id}' graph_attr")

    _validate_cluster_hierarchy(clusters)

    for node in nodes:
        cluster = node.get("cluster")
        if cluster is not None and (not isinstance(cluster, str) or not cluster.strip()):
            raise ValueError(f"Node '{node['id']}' cluster must be a non-empty string.")
        if cluster and cluster not in cluster_ids:
            raise ValueError(f"Node '{node['id']}' references unknown cluster '{cluster}'.")

    for edge in edges:
        src = edge.get("from")
        dst = edge.get("to")
        if not isinstance(src, str) or not src.strip() or not isinstance(dst, str) or not dst.strip():
            raise ValueError("Every edge must include 'from' and 'to'.")
        if src not in node_ids or dst not in node_ids:
            raise ValueError(f"Edge '{src} -> {dst}' references unknown nodes.")
        mode = str(edge.get("mode", "forward")).lower()
        if mode not in {"forward", "reverse", "undirected"}:
            raise ValueError(
                f"Edge '{src} -> {dst}' has invalid mode '{mode}'. "
                "Use forward, reverse, or undirected."
            )
        if "attrs" in edge:
            _validate_mapping(edge["attrs"], f"edge '{src} -> {dst}' attrs")
        if edge_attributes(edge).get("dir", "forward") not in ("forward", "back", "none", "both"):
            raise ValueError(f"Edge '{src} -> {dst}' has invalid dir.")


def spec_counts(spec: dict[str, Any]) -> dict[str, int]:
    return {
        "nodes": len(spec.get("nodes", [])),
        "edges": len(spec.get("edges", [])),
        "clusters": len(spec.get("clusters", [])),
    }


def edge_attributes(edge: dict[str, Any]) -> dict[str, Any]:
    attrs = dict(edge.get("attrs") or {})
    for key in ("label", "color", "style", "penwidth", "dir"):
        value = edge.get(key)
        if value is not None:
            attrs[key] = value
    return _graphviz_attrs(attrs, "edge attributes")


def _resolve_icon(icon: str | None, *, node_id: str):
    require_diagrams()
    if not icon:
        return Node

    icon_ref = resolve_spec_icon(icon)
    if icon_ref is None:
        raise ValueError(f"Node '{node_id}' references unknown icon '{icon}'.")

    icon_factory = load_icon_factory(icon_ref)
    if icon_factory is Blank and icon_ref != "diagrams.generic.blank.Blank":
        raise ValueError(f"Node '{node_id}' could not load icon '{icon}' ({icon_ref}).")
    return icon_factory


def _plain_node_attributes(global_node_attr: dict[str, Any]) -> dict[str, str]:
    return {
        key: value
        for key, value in PLAIN_NODE_ATTR.items()
        if key not in global_node_attr
    }


def _build_cluster_children(clusters: list[dict[str, Any]]) -> dict[str | None, list[dict[str, Any]]]:
    children: dict[str | None, list[dict[str, Any]]] = defaultdict(list)
    by_id = {c["id"]: c for c in clusters}

    for cluster in clusters:
        parent = cluster.get("parent")
        if parent and parent not in by_id:
            raise ValueError(f"Cluster '{cluster['id']}' references unknown parent cluster '{parent}'.")
        children[parent].append(cluster)
    return children


def render_spec_diagram(
    spec: dict[str, Any],
    output_prefix: Path,
    *,
    output_format: str = "png",
    direction: str | None = None,
) -> Path:
    require_diagrams()
    validate_spec(spec)

    title = str(spec.get("title") or "Architecture Diagram")
    render_direction = direction or str(spec.get("direction") or "TB")

    graph_attr = dict(DEFAULT_GRAPH_ATTR)
    graph_attr.update(_graphviz_attrs(spec.get("graph_attr", {}), "graph_attr"))

    node_attr = dict(DEFAULT_NODE_ATTR)
    node_attr.update(_graphviz_attrs(spec.get("node_attr", {}), "node_attr"))
    plain_node_attr = _plain_node_attributes(spec.get("node_attr") or {})

    edge_attr = dict(DEFAULT_EDGE_ATTR)
    edge_attr.update(_graphviz_attrs(spec.get("edge_attr", {}), "edge_attr"))

    nodes_by_cluster: dict[str | None, list[dict[str, Any]]] = defaultdict(list)
    default_ids = {}
    for index, node in enumerate(spec.get("nodes", [])):
        nodes_by_cluster[node.get("cluster")].append(node)
        default_ids[node["id"]] = f"dg_{index}"

    cluster_children = _build_cluster_children(spec.get("clusters", []))
    node_objs: dict[str, Any] = {}

    def render_nodes_for_cluster(cluster_id: str | None) -> None:
        for node in nodes_by_cluster.get(cluster_id, []):
            icon = node.get("icon")
            label = str(node.get("label") or node.get("name") or node["id"])

            node_kwargs = {"nodeid": default_ids[node["id"]]}
            if not node.get("icon"):
                node_kwargs.update(plain_node_attr)
            status = str(node.get("status", "")).lower()
            if status in STATUS_STYLES:
                node_kwargs.update(STATUS_STYLES[status])
            node_kwargs.update(_graphviz_attrs(node.get("attrs", {}), "attrs"))

            width = node.get("wrap_width", spec.get("wrap_width", DEFAULT_LABEL_WIDTH))
            layout = node.get("icon_layout", spec.get("icon_layout"))
            size = node.get("icon_size", spec.get("icon_size"))
            if "description" in node or (icon and (layout or size)):
                node_objs[node["id"]] = detailed_node(
                    label, resolve_spec_icon(icon), attrs=node_kwargs,
                    description=node.get("description", ""), layout=layout or "above",
                    size=size or 48, width=width,
                )
            else:
                icon_class = _resolve_icon(icon, node_id=node["id"])
                node_objs[node["id"]] = icon_class(wrap_graphviz_label(label, width=width), **node_kwargs)

    def render_cluster(cluster: dict[str, Any]) -> None:
        label = str(cluster.get("label") or cluster["id"])
        with Cluster(label, graph_attr=_graphviz_attrs(cluster.get("graph_attr", {}), "graph_attr")):
            render_nodes_for_cluster(cluster["id"])
            for child in cluster_children.get(cluster["id"], []):
                render_cluster(child)

    output_prefix = output_prefix.resolve()
    output_prefix.parent.mkdir(parents=True, exist_ok=True)

    with Diagram(
        title,
        filename=str(output_prefix),
        show=False,
        outformat="dot" if output_format == "drawio" else output_format,
        direction=render_direction,
        graph_attr=graph_attr,
        node_attr=node_attr,
        edge_attr=edge_attr,
    ) as diagram:
        render_nodes_for_cluster(None)
        for root_cluster in cluster_children.get(None, []):
            render_cluster(root_cluster)

        for edge in spec.get("edges", []):
            src, dst, attrs = _edge_layout(edge, edge_attr)
            # Diagrams' operators overwrite explicit Graphviz directions and fonts.
            diagram.dot.edge(node_objs[src].nodeid, node_objs[dst].nodeid, **attrs)

    output_path = output_prefix.parent / f"{output_prefix.name}.{output_format}"
    if output_format == "drawio":
        from .renderers.drawio import export_dot_to_drawio

        export_dot_to_drawio(output_prefix.with_name(output_prefix.name + ".dot"), output_path)
    if output_format == "svg":
        _inline_svg_image_refs(output_path)
    return output_path


def _edge_layout(edge: dict, defaults: dict) -> tuple[str, str, dict]:
    src, dst = edge["from"], edge["to"]
    attrs = {**defaults, **edge_attributes(edge)}
    mode = edge.get("mode", "forward").lower()
    if mode == "reverse":
        src, dst = dst, src
    elif mode == "undirected":
        attrs["dir"] = "none"
    return src, dst, attrs


def _semantic_edges(spec: dict) -> set[tuple[str, str, str, str]]:
    result = set()
    for edge in spec.get("edges", []):
        src, dst, attrs = _edge_layout(edge, spec.get("edge_attr", {}))
        direction = attrs.get("dir", "forward")
        if direction == "back":
            src, dst = dst, src
        if direction in {"none", "both"} and dst < src:
            src, dst = dst, src
        arrow = {"none": "--", "both": "<->"}.get(direction, "->")
        result.add((src, arrow, dst, attrs.get("label", "")))
    return result


def _describe_edges(edges: set[tuple[str, str, str, str]]) -> list[str]:
    return sorted(
        f"{src} {arrow} {dst}" + (f" ({label})" if label else "")
        for src, arrow, dst, label in edges
    )


def compare_specs(current_spec: dict[str, Any], future_spec: dict[str, Any]) -> dict[str, list[str]]:
    cur_nodes = {str(node["id"]) for node in current_spec.get("nodes", [])}
    fut_nodes = {str(node["id"]) for node in future_spec.get("nodes", [])}

    cur_edges = _semantic_edges(current_spec)
    fut_edges = _semantic_edges(future_spec)

    return {
        "nodes_added": sorted(fut_nodes - cur_nodes),
        "nodes_removed": sorted(cur_nodes - fut_nodes),
        "edges_added": _describe_edges(fut_edges - cur_edges),
        "edges_removed": _describe_edges(cur_edges - fut_edges),
    }


def write_compare_summary(summary: dict[str, list[str]], path: Path) -> None:
    lines = ["# Architecture Diff", ""]
    for key, title in (
        ("nodes_added", "Nodes Added"),
        ("nodes_removed", "Nodes Removed"),
        ("edges_added", "Edges Added"),
        ("edges_removed", "Edges Removed"),
    ):
        lines.append(f"## {title}")
        entries = summary[key]
        if not entries:
            lines.append("- None")
        else:
            for entry in entries:
                lines.append(f"- {entry}")
        lines.append("")

    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(lines), encoding="utf-8")
