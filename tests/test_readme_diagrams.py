"""Keep the README examples runnable and the selected import arrows honest."""

import ast
from pathlib import Path
import shutil
import xml.etree.ElementTree as ET

import pytest

from agent_diagrams.spec_workflows import (
    DIAGRAMS_IMPORT_ERROR,
    load_data_file,
    render_spec_diagram,
    validate_spec,
)

ROOT = Path(__file__).resolve().parents[1]
SPECS = ROOT / "docs" / "diagrams"


def test_module_map_only_shows_real_direct_imports():
    spec = load_data_file(SPECS / "modules.yaml")
    imports = {}
    for node in spec["nodes"]:
        name = node["id"]
        path = ROOT / "src" / "agent_diagrams" / (name.replace(".", "/") + ".py")
        assert node["label"] == path.name
        imports[name] = set()
        for entry in ast.walk(ast.parse(path.read_text())):
            if not isinstance(entry, ast.ImportFrom) or not entry.module:
                continue
            if entry.level == 1:
                parent = name.rpartition(".")[0]
                imports[name].add(f"{parent}.{entry.module}" if parent else entry.module)
            elif entry.module.startswith("agent_diagrams."):
                imports[name].add(entry.module.removeprefix("agent_diagrams."))
    for edge in spec["edges"]:
        assert edge["to"] in imports[edge["from"]], edge


def test_graph_views_have_matching_entities_and_relationships():
    def topology(name):
        spec = load_data_file(SPECS / name)
        return (
            {node["id"] for node in spec["nodes"]},
            {(edge["from"], edge["to"], edge.get("style")) for edge in spec["edges"]},
        )

    assert topology("graph-icons.yaml") == topology("graph.yaml")


@pytest.mark.skipif(not shutil.which("dot") or DIAGRAMS_IMPORT_ERROR is not None, reason="Requires Graphviz")
@pytest.mark.parametrize("name", ["architecture", "graph", "graph-icons", "modules"])
def test_readme_svg_contains_each_label_description_and_embedded_icon(name, tmp_path):
    spec = load_data_file(SPECS / f"{name}.yaml")
    validate_spec(spec)
    root = ET.parse(render_spec_diagram(spec, tmp_path / name, output_format="svg"))
    nodes = root.findall(".//{*}g[@class='node']")
    assert len(nodes) == len(spec["nodes"])
    assert len(root.findall(".//{*}g[@class='edge']")) == len(spec["edges"])
    by_id = {node.findtext("{*}title"): node for node in nodes}
    for index, entry in enumerate(spec["nodes"]):
        node = by_id[entry.get("attrs", {}).get("nodeid", f"dg_{index}")]
        text = "".join(t.text or "" for t in node.findall("{*}text"))
        expected = entry["label"] + entry.get("description", "")
        assert "".join(text.split()) == "".join(expected.split()), entry["id"]
        if "icon" in entry:
            image = node.find("{*}image")
            assert image.attrib["{http://www.w3.org/1999/xlink}href"].startswith("data:image/png;base64,")


@pytest.mark.skipif(not shutil.which("dot") or DIAGRAMS_IMPORT_ERROR is not None, reason="Requires Graphviz")
def test_gallery_comparison_renders_both_states_in_each_format(tmp_path):
    import json

    from agent_diagrams.cli import build_composite_parser

    args = build_composite_parser().parse_args([
        "compare", "--spec", str(ROOT / "examples/gallery/migration.yaml"),
        "--out-dir", str(tmp_path), "--output-prefix", "migration",
        "--format", "svg", "--format", "png", "--format", "drawio",
    ])
    args.func(args)
    for state, count in (("current", 3), ("future", 5)):
        name = f"migration_{state}"
        assert (tmp_path / f"{name}.png").read_bytes().startswith(b"\x89PNG")
        assert ET.parse(tmp_path / f"{name}.drawio").getroot().tag == "mxfile"
        svg = ET.parse(tmp_path / f"{name}.svg")
        assert len(svg.findall(".//{*}g[@class='node']")) == count
    diff = json.loads((tmp_path / "migration_diff.json").read_text())
    assert diff["nodes_added"] == ["jobs", "worker"]
