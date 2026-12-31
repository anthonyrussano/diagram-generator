from __future__ import annotations

import base64
import json
import shutil
import xml.etree.ElementTree as ET
from zipfile import ZipFile

import pytest

from agent_diagrams.cli import main
from agent_diagrams.icon_catalog import WORKFLOW_ICONS, resolve_asset_path, resolve_spec_icon
from agent_diagrams.model import Edge, GraphData, Node
from agent_diagrams.normalize import dedupe_graph, graph_for_rendering
from agent_diagrams.spec_workflows import (
    DIAGRAMS_IMPORT_ERROR,
    compare_specs,
    normalize_state_spec,
    render_spec_diagram,
    validate_spec,
)

needs_graphviz = pytest.mark.skipif(
    not shutil.which("dot") or DIAGRAMS_IMPORT_ERROR is not None, reason="Requires Graphviz and Diagrams"
)


@pytest.mark.parametrize("attrs, message", [
    ({"icon_layout": "sideways"}, "icon_layout"),
    ({"wrap_width": 0}, "wrap_width"),
    ({"icon_size": True}, "icon_size"),
    pytest.param({"icon": "python.typo"}, "unknown icon", marks=needs_graphviz),
    ({"description": ["field"]}, "description"),
])
def test_spec_preflight_rejects_invalid_details(attrs, message):
    with pytest.raises(ValueError, match=message):
        validate_spec({"nodes": [{"id": "a", **attrs}]})


def test_validation_rejects_colliding_graphviz_ids_and_empty_states():
    with pytest.raises(ValueError, match="Duplicate Graphviz"):
        validate_spec({"nodes": [{"id": name, "attrs": {"nodeid": "same"}} for name in "ab"]})
    with pytest.raises(ValueError, match="nonempty"):
        normalize_state_spec({"states": {}})


def test_workflow_icons_are_packaged_and_resolvable():
    for name in WORKFLOW_ICONS:
        path = resolve_asset_path(resolve_spec_icon(f"custom.workflow.{name}"))
        assert path.read_bytes().startswith(b"\x89PNG")
        assert path.with_suffix(".svg").is_file()


@needs_graphviz
@pytest.mark.parametrize("layout", ["above", "left"])
def test_detailed_layout_measures_images_and_text_and_preserves_editable_content(tmp_path, layout):
    spec = {
        "icon_layout": layout, "wrap_width": 16, "icon_size": 36,
        "node_attr": {"fontsize": 12}, "edge_attr": {"constraint": True},
        "nodes": [
            {"id": "a", "label": "A & B", "icon": "custom.workflow.GraphData",
             "description": 'Route <input>\n"quoted" values\n0123456789abcdefXYZ'},
            {"id": "b", "label": "Review", "description": "No icon"},
        ],
        "edges": [{"from": "a", "to": "b", "dir": "both", "label": "checks"}],
    }
    svg = render_spec_diagram(spec, tmp_path / "diagram", output_format="svg")
    assert svg.read_bytes() == render_spec_diagram(spec, tmp_path / "again", output_format="svg").read_bytes()
    root = ET.parse(svg)
    node = root.find(".//{*}g[@class='node']")
    image = node.find("{*}image")
    data = image.attrib["{http://www.w3.org/1999/xlink}href"]
    assert data.startswith("data:image/png;base64,")
    assert base64.b64decode(data.split(",")[1], validate=True).startswith(b"\x89PNG")
    text = node.findall("{*}text")
    assert [t.text for t in text] == ['A & B', 'Route <input>', '"quoted" values', '0123456789abcdef', 'XYZ']
    if layout == "above":
        bottom = float(image.get("y")) + float(image.get("height").removesuffix("px"))
        assert bottom < min(float(t.get("y")) for t in text)
    else:
        right = float(image.get("x")) + float(image.get("width").removesuffix("px"))
        assert right < min(float(t.get("x")) for t in text)
    drawio = render_spec_diagram(spec, tmp_path / "diagram", output_format="drawio")
    cells = ET.parse(drawio)
    first, second = cells.findall(".//mxCell[@vertex='1']")
    assert first.get("value") == "\n".join(t.text for t in text)
    assert "image=data:image/png," in first.get("style")
    assert "imageWidth=36" in first.get("style")
    assert second.get("value") == "Review\nNo icon"
    edge = cells.find(".//mxCell[@edge='1']")
    assert "startArrow=classic" in edge.get("style") and "endArrow=classic" in edge.get("style")


def test_compare_uses_actual_arrow_direction():
    current = {"edges": [{"from": "a", "to": "b", "mode": "reverse"}]}
    same = {"edges": [{"from": "b", "to": "a"}]}
    assert not compare_specs(current, same)["edges_added"]
    future = {"edges": [{"from": "a", "to": "b", "mode": "undirected"}]}
    diff = compare_specs(current, future)
    assert diff["edges_removed"] == ["b -> a"]
    assert diff["edges_added"] == ["a -- b"]
    future["edges"][0] = {"from": "b", "to": "a", "dir": "both"}
    assert compare_specs(current, future)["edges_added"] == ["a <-> b"]


def test_duplicate_descriptions_and_cross_source_references_survive_merge():
    first = Node("a", "a", "service", "json")
    graph = GraphData(
        [first, Node("a", "api", "service", "json", description="Main API"),
         Node("b", "worker", "deployment", "kubernetes")],
        [Edge("a", "b", "calls", "json")],
    )
    visible, warnings = graph_for_rendering(dedupe_graph(graph))
    assert len(visible.edges) == 1 and not warnings
    assert visible.nodes[0].description == "Main API"
    assert not first.description and first.label == "a"


@needs_graphviz
def test_review_bundle_only_includes_current_outputs_and_resolved_connections(tmp_path, monkeypatch):
    path = tmp_path / "input.json"
    path.write_text(json.dumps({
        "nodes": [
            {"id": "a", "label": "API", "description": "Read <input>\nSecond line",
             "attrs": {"icon": "python", "private": "omit-me"}},
            {"id": "b", "label": "Queue", "attrs": {"icon": "aws.sqs"}},
        ],
        "edges": [
            {"src": "a", "dst": "b", "rel": "request | response"},
            {"src": "b", "dst": "unseen", "rel": "failed"},
        ],
    }))
    args = ["diagram-gen", "--source", "json", "--json", str(path), "--name", "test", "--out-dir", str(tmp_path)]
    monkeypatch.setattr("sys.argv", args + ["--review-bundle"])
    main()
    with ZipFile(tmp_path / "test.zip") as bundle:
        canonical = json.loads(bundle.read("test.graph.json"))
        assert len(canonical["edges"]) == 2
        assert canonical["metadata"]["omitted_diagram_edges"] == 1
        assert canonical["nodes"][0]["description"] == "Read <input>\nSecond line"
        assert b"unseen" in bundle.read("test.blindspots.md")
        for suffix in ("mmd", "diagram.svg", "diagram.drawio", "ferroprint.json"):
            content = bundle.read("test." + suffix)
            assert b"Second line" in content
            assert b"unseen" not in content and b"omit-me" not in content
        assert b"request #124; response" in bundle.read("test.mmd")
        sheet = json.loads(bundle.read("test.ferroprint.json"))["sheets"][0]
        assert sheet["nodes"][0]["sub"] == "Read <input>\nSecond line"
        assert len(sheet["edges"]) == 1

    private = tmp_path / "test" / "unrelated.txt"
    private.write_text("local notes")
    path.write_text('{"nodes": [{"id":"new"}]}')
    monkeypatch.setattr("sys.argv", args + ["--zip-artifacts"])
    main()
    assert private.read_text() == "local notes"
    with ZipFile(tmp_path / "test.zip") as bundle:
        assert set(bundle.namelist()) == {"test.graph.json", "test.mmd"}


def test_optional_catalog_unavailable_warns_without_rejecting_valid_specs(monkeypatch):
    monkeypatch.setattr("agent_diagrams.spec_workflows.DIAGRAMS_IMPORT_ERROR", ImportError())
    with pytest.warns(UserWarning, match="Icon verification skipped"):
        validate_spec({"nodes": [{"id": "terraform", "icon": "onprem.iac.Terraform"}]})


@needs_graphviz
def test_collector_icon_and_wrap_flags_only_change_display(tmp_path, monkeypatch):
    source = tmp_path / "input.json"
    source.write_text('{"nodes":[{"id":"test","label":"Wide label","attrs":{"icon":"python"}}]}')
    args = ["diagram-gen", "--source", "json", "--json", str(source), "--out-dir", str(tmp_path),
            "--diagram-format", "drawio", "--diagram-icon-layout", "left",
            "--diagram-icon-size", "40", "--diagram-wrap-width", "5"]
    monkeypatch.setattr("sys.argv", args)
    main()
    node = ET.parse(tmp_path / "infra.diagram.drawio").find(".//mxCell[@vertex='1']")
    assert "imageWidth=40" in node.get("style") and "imageAlign=left" in node.get("style")
    assert node.get("value") == "Wide\nlabel"
    assert json.loads((tmp_path / "infra.graph.json").read_text())["nodes"][0]["label"] == "Wide label"
    monkeypatch.setattr("sys.argv", args[:-1] + ["0"])
    with pytest.raises(SystemExit, match="2"):
        main()
