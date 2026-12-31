from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
import zipfile
from pathlib import Path
from tempfile import TemporaryDirectory

import yaml

from .icon_catalog import list_icon_catalog
from .collectors import (
    collect_from_aws_cli,
    collect_from_helm_charts,
    collect_from_json,
    collect_from_kubernetes,
    collect_from_terraform,
    discover_files,
)
from .live_k8s import annotate_spec, generate_namespace_spec, summarize_namespace
from .model import GraphData
from .normalize import dedupe_graph, graph_for_rendering
from .renderers.diagrams_renderer import render_with_diagrams, unresolved_icon_nodes
from .renderers.images import (
    CONTAINER_ENGINES,
    DEFAULT_IMAGE,
    MERMAID_RUNTIMES,
    extract_mermaid_block,
    render_mermaid_image,
)
from .renderers.ferroprint import render_ferroprint
from .renderers.json_renderer import render_json
from .renderers.mermaid import render_mermaid
from .blind_spots import collect_blind_spots, write_blind_spots_json, write_blind_spots_md
from .spec_workflows import (
    compare_specs,
    load_data_file,
    normalize_state_spec,
    render_spec_diagram,
    spec_counts,
    validate_spec,
    write_compare_summary,
)

COMPOSITE_COMMANDS = {"spec", "spec-batch", "compare", "k8s", "aws-boto3", "icons", "python", "mermaid", "statechart"}


def _merge_graphs(graphs: list[GraphData]) -> GraphData:
    merged = GraphData(metadata={"sources": [g.metadata for g in graphs]})
    for graph in graphs:
        merged.nodes.extend(graph.nodes)
        merged.edges.extend(graph.edges)
    return dedupe_graph(merged)


def _resolve_output_prefix(prefix: str, out_dir: str) -> Path:
    path = Path(prefix)
    if not path.is_absolute() and path.parent == Path("."):
        path = Path(out_dir) / path
    path = path.resolve()
    path.parent.mkdir(parents=True, exist_ok=True)
    return path


def _resolve_output_file(filename: str, out_dir: str) -> Path:
    path = Path(filename)
    if not path.is_absolute() and path.parent == Path("."):
        path = Path(out_dir) / path.name
    path = path.resolve()
    path.parent.mkdir(parents=True, exist_ok=True)
    return path


def _write_data_file(data: dict, path: Path) -> None:
    if path.suffix.lower() in {".yaml", ".yml"}:
        path.write_text(yaml.safe_dump(data, default_flow_style=False, sort_keys=False), encoding="utf-8")
        return
    path.write_text(json.dumps(data, indent=2), encoding="utf-8")


def _positive_int(value: str) -> int:
    result = int(value)
    if result < 1:
        raise argparse.ArgumentTypeError("expected a positive integer")
    return result


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Generate infrastructure diagrams from AWS, Terraform, JSON, and Kubernetes sources",
        epilog=(
            "Composite workflows are also available: diagram-gen spec --help, "
            "diagram-gen spec-batch --help, "
            "diagram-gen compare --help, diagram-gen k8s --help, diagram-gen aws-boto3 --help, "
            "diagram-gen icons --help, diagram-gen python --help, "
            "diagram-gen mermaid --help, diagram-gen statechart --help"
        ),
    )
    parser.add_argument("--source", action="append", choices=["aws", "terraform", "json", "kubernetes"], help="Explicit sources to scan")
    parser.add_argument("--discover", action="store_true", help="Auto-discover local json/tf/tfstate/tf.json/k8s manifest files")
    parser.add_argument("--root", default=".", help="Root folder for discovery")
    parser.add_argument("--profile", default="default", help="AWS profile")
    parser.add_argument("--region", default="us-east-1", help="AWS region")
    parser.add_argument("--json", nargs="*", default=[], help="Explicit JSON files")
    parser.add_argument("--terraform", nargs="*", default=[], help="Terraform files (.tf, .tfstate, .tf.json) or module directories")
    parser.add_argument("--k8s", nargs="*", default=[], help="Explicit Kubernetes manifest files")
    parser.add_argument("--helm-chart", nargs="*", default=[], help="Helm chart directories to render with 'helm template'")
    parser.add_argument("--helm-values", nargs="*", default=[], help="Optional Helm values files")
    parser.add_argument("--helm-namespace", default="default", help="Namespace to use for Helm template rendering")
    parser.add_argument("--helm-release-prefix", default="diagram", help="Release name prefix used for Helm template rendering")
    parser.add_argument("--live-k8s", action="store_true", help="Include live kubernetes resources via kubectl")
    parser.add_argument("--out-dir", default="output", help="Output directory")
    parser.add_argument("--name", default="infra", help="Output base name")
    parser.add_argument("--direction", default="LR", choices=["LR", "TB", "RL", "BT"], help="Diagram direction")
    parser.add_argument("--svg", action="store_true", help="Render Mermaid output to SVG")
    parser.add_argument("--png", action="store_true", help="Render Mermaid output to PNG")
    parser.add_argument("--mermaid-image", default=DEFAULT_IMAGE, help="Container image for mermaid-cli")
    parser.add_argument(
        "--mermaid-runtime",
        default="auto",
        choices=MERMAID_RUNTIMES,
        help="Mermaid image runtime: native mmdc, a container, or automatic detection",
    )
    parser.add_argument(
        "--container-engine",
        default="auto",
        choices=CONTAINER_ENGINES,
        help="Container engine for Mermaid rendering: Docker, Podman, or automatic detection",
    )
    parser.add_argument("--mermaid-theme", default=None, help="Optional Mermaid theme (default/dark/forest/neutral)")
    parser.add_argument("--mermaid-background", default="transparent", help="Image background color (transparent/white/etc)")
    parser.add_argument(
        "--diagram-format",
        action="append",
        choices=["png", "svg", "pdf", "drawio"],
        help="Optional non-Mermaid output format rendered with python-diagrams (repeat for multiple outputs)",
    )
    parser.add_argument("--diagram-wrap-width", type=_positive_int, default=32,
                        help="Graphviz display characters per line (default: 32)")
    parser.add_argument("--diagram-icon-layout", choices=["above", "left"], default="above",
                        help="Position of Graphviz icons relative to the label")
    parser.add_argument("--diagram-icon-size", type=_positive_int, default=48,
                        help="Graphviz icon size in points (default: 48)")
    parser.add_argument("--diagram-title", default="Infrastructure Diagram", help="Title for non-Mermaid rendered diagram")
    parser.add_argument("--artifact-folder", action="store_true", help="Write outputs into out-dir/<name>/")
    parser.add_argument("--zip-artifacts", action="store_true", help="Zip all outputs into out-dir/<name>.zip")
    parser.add_argument("--ferroprint", action="store_true", help="Export an editable Ferroprint JSON sheet alongside the graph")
    parser.add_argument(
        "--review-bundle",
        action="store_true",
        help="Render a review-ready bundle: graph JSON, Mermaid source, Graphviz SVG/PNG, editable draw.io/Ferroprint, and ZIP",
    )
    return parser


def build_composite_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description=(
            "Composite diagram workflows: spec rendering, current-vs-future comparison, "
            "and live Kubernetes discovery/annotation."
        )
    )
    commands = parser.add_subparsers(dest="command", required=True)

    mermaid_parser = commands.add_parser(
        "mermaid", help="Render an existing Mermaid file or fenced Markdown block to SVG and PNG"
    )
    mermaid_parser.add_argument("--input", required=True, help="Mermaid .mmd or Markdown file containing a Mermaid fence")
    mermaid_parser.add_argument("--out-dir", default="output", help="Output directory")
    mermaid_parser.add_argument("--output", "-o", help="Output name (defaults to input file stem)")
    mermaid_parser.add_argument(
        "--format", action="append", choices=["svg", "png"],
        help="Image format; repeat as needed (default: both SVG and PNG)",
    )
    mermaid_parser.add_argument("--mermaid-image", default=DEFAULT_IMAGE, help="Container image for mermaid-cli")
    mermaid_parser.add_argument("--mermaid-runtime", default="auto", choices=MERMAID_RUNTIMES)
    mermaid_parser.add_argument("--container-engine", default="auto", choices=CONTAINER_ENGINES)
    mermaid_parser.add_argument("--mermaid-theme", default=None)
    mermaid_parser.add_argument("--mermaid-background", default="transparent")
    mermaid_parser.set_defaults(func=run_mermaid_mode)

    statechart_parser = commands.add_parser(
        "statechart", help="TLA+/TLC model-check a state machine and generate a Mermaid statechart"
    )
    statechart_parser.add_argument("--spec", required=True, help="TLA+ .tla specification")
    statechart_parser.add_argument("--config", help="TLC .cfg file (defaults beside spec)")
    statechart_parser.add_argument("--view", help="Optional JS view module defining states and transitions")
    statechart_parser.add_argument("--out", help="New or empty output directory")
    statechart_parser.add_argument(
        "--render", choices=["svg", "png"],
        help="Render a generated chart as themed SVG, or SVG+PNG using Pele",
    )
    statechart_parser.set_defaults(func=run_statechart_mode)

    python_parser = commands.add_parser("python", help="Render a trusted Python script using the Diagrams DSL")
    python_parser.add_argument("--script", required=True, help="Trusted .py script; executes with your user/container permissions")
    python_parser.add_argument("--out-dir", default="output", help="Output directory")
    python_parser.add_argument("--output", "-o", default="architecture", help="Output prefix (multiple diagrams get -2, -3 suffixes)")
    python_parser.add_argument("--format", action="append", choices=["png", "svg", "pdf", "dot", "drawio"], help="Output format; repeat as needed (default: png)")
    python_parser.add_argument("--timeout", type=int, default=90, help="Script and rendering time limit in seconds (default: 90)")
    python_parser.set_defaults(func=run_python_mode)

    icons_parser = commands.add_parser("icons", help="List available non-Mermaid node icons")
    icons_parser.add_argument("--search", help="Filter canonical icon names")
    icons_parser.add_argument("--provider", help="Filter by provider (for example: programming, saas, aws)")
    icons_parser.add_argument("--json", action="store_true", help="Print machine-readable JSON")
    icons_parser.set_defaults(func=run_icons_mode)

    spec_parser = commands.add_parser("spec", help="Render a diagram from a JSON/YAML spec")
    spec_parser.add_argument("--spec", required=True, help="Path to spec file")
    spec_parser.add_argument("--state", help="State name when spec contains a 'states' object")
    spec_parser.add_argument("--out-dir", default="output", help="Output directory for relative artifact paths")
    spec_parser.add_argument("--output", "-o", default="architecture", help="Output file prefix")
    spec_parser.add_argument(
        "--format",
        action="append",
        choices=["png", "pdf", "svg", "drawio"],
        help="Output format; repeat for multiple formats (default: png)",
    )
    spec_parser.add_argument("--direction", choices=["TB", "LR", "BT", "RL"], help="Override diagram direction")
    spec_parser.add_argument("--check", action="store_true", help="Validate and print counts without rendering")
    spec_parser.set_defaults(func=run_spec_mode)

    batch_parser = commands.add_parser("spec-batch", help="Validate or render a directory of diagram specs")
    batch_parser.add_argument("--spec-dir", required=True, help="Directory containing JSON/YAML specs")
    batch_parser.add_argument(
        "--pattern",
        action="append",
        help="File glob relative to spec-dir; repeat as needed (defaults: *.yaml, *.yml, *.json)",
    )
    batch_parser.add_argument("--recursive", action="store_true", help="Search matching specs recursively")
    batch_parser.add_argument("--state", help="State name when specs contain a 'states' object")
    batch_parser.add_argument("--out-dir", default="output", help="Output directory")
    batch_parser.add_argument(
        "--format",
        action="append",
        choices=["png", "pdf", "svg", "drawio"],
        help="Output format; repeat for multiple formats (default: png)",
    )
    batch_parser.add_argument("--direction", choices=["TB", "LR", "BT", "RL"], help="Override diagram direction")
    batch_parser.add_argument("--check", action="store_true", help="Validate all specs and print counts without rendering")
    batch_parser.set_defaults(func=run_spec_batch_mode)

    compare_parser = commands.add_parser("compare", help="Render current/future diagrams and produce a diff")
    compare_parser.add_argument("--spec", help="Single spec file containing states.current and states.future")
    compare_parser.add_argument("--current", help="Current-state spec file")
    compare_parser.add_argument("--future", help="Future-state spec file")
    compare_parser.add_argument("--out-dir", default="output", help="Output directory for relative artifact paths")
    compare_parser.add_argument("--output-prefix", "-o", default="architecture_compare", help="Output prefix")
    compare_parser.add_argument(
        "--format", action="append", choices=["png", "pdf", "svg", "drawio"],
        help="Output format; repeat for multiple formats (default: png)",
    )
    compare_parser.add_argument("--direction", choices=["TB", "LR", "BT", "RL"], help="Override diagram direction")
    compare_parser.set_defaults(func=run_compare_mode)

    aws_parser = commands.add_parser("aws-boto3", help="Fetch AWS resources via boto3 and render a rich diagram")
    aws_parser.add_argument("--profile", "-p", required=True, help="AWS profile name")
    aws_parser.add_argument("--region", "-r", required=True, help="AWS region")
    aws_parser.add_argument("--tag", "-t", default="", help="Optional tag keyword filter")
    aws_parser.add_argument("--out-dir", default="output", help="Output directory for relative artifact paths")
    aws_parser.add_argument("--output", "-o", default="aws_architecture", help="Output file prefix")
    aws_parser.add_argument("--format", default="png", choices=["png", "pdf", "svg", "drawio"], help="Output format")
    aws_parser.add_argument("--direction", choices=["TB", "LR", "BT", "RL"], help="Diagram direction override")
    aws_parser.add_argument("--export-json", help="Optional path to save fetched AWS inventory JSON")
    aws_parser.set_defaults(func=run_aws_boto3_mode)

    k8s_parser = commands.add_parser("k8s", help="Live Kubernetes workflows")
    k8s_commands = k8s_parser.add_subparsers(dest="k8s_command", required=True)

    discover_parser = k8s_commands.add_parser("discover", help="Auto-generate a spec and diagram from a live namespace")
    discover_parser.add_argument("--namespace", "-n", required=True, help="Kubernetes namespace to discover")
    discover_parser.add_argument("--context", help="kubectl context (defaults to current context)")
    discover_parser.add_argument("--title", help="Diagram title")
    discover_parser.add_argument("--direction", default="LR", choices=["TB", "LR", "BT", "RL"])
    discover_parser.add_argument("--out-dir", default="output", help="Output directory for relative artifact paths")
    discover_parser.add_argument("--output", "-o", default="k8s_namespace", help="Output file prefix")
    discover_parser.add_argument("--format", default="png", choices=["png", "pdf", "svg", "drawio"])
    discover_parser.add_argument("--export-spec", help="Also save the generated spec to this path")
    discover_parser.set_defaults(func=run_k8s_discover_mode)

    annotate_parser = k8s_commands.add_parser("annotate", help="Overlay live status onto an existing spec")
    annotate_parser.add_argument("--spec", required=True, help="Path to existing spec file")
    annotate_parser.add_argument("--state", help="State name when spec contains a 'states' object")
    annotate_parser.add_argument("--namespaces", help="Comma-separated namespaces to query (default: infer from spec)")
    annotate_parser.add_argument("--context", help="kubectl context (defaults to current context)")
    annotate_parser.add_argument("--out-dir", default="output", help="Output directory for relative artifact paths")
    annotate_parser.add_argument("--output", "-o", default="annotated", help="Output file prefix")
    annotate_parser.add_argument("--format", default="png", choices=["png", "pdf", "svg", "drawio"])
    annotate_parser.add_argument("--direction", choices=["TB", "LR", "BT", "RL"], help="Override diagram direction")
    annotate_parser.add_argument("--export-spec", help="Also save the annotated spec to this path")
    annotate_parser.set_defaults(func=run_k8s_annotate_mode)

    summarize_parser = k8s_commands.add_parser("summarize", help="Print JSON summary of live namespace state")
    summarize_parser.add_argument("--namespaces", "-n", required=True, help="Comma-separated namespaces")
    summarize_parser.add_argument("--context", help="kubectl context (defaults to current context)")
    summarize_parser.set_defaults(func=run_k8s_summarize_mode)

    return parser


def _load_validated_spec(path: Path, state: str | None = None) -> dict:
    try:
        spec = load_data_file(path)
        state_spec = normalize_state_spec(spec, state=state)
        validate_spec(state_spec)
    except (ValueError, yaml.YAMLError) as exc:
        raise ValueError(f"{path}: {exc}") from exc
    return state_spec


def _requested_formats(args: argparse.Namespace) -> list[str]:
    return list(dict.fromkeys(args.format or ["png"]))


def _print_spec_counts(label: str, spec: dict) -> None:
    counts = spec_counts(spec)
    print(
        f"{label}: Nodes: {counts['nodes']} | Edges: {counts['edges']} | "
        f"Clusters: {counts['clusters']}"
    )


def _apply_review_bundle(args: argparse.Namespace) -> None:
    """Select matching Graphviz previews and an editable draw.io scene in one bundle."""
    if not args.review_bundle:
        return
    args.diagram_format = list(dict.fromkeys([*(args.diagram_format or []), "svg", "png", "drawio"]))
    args.artifact_folder = True
    args.zip_artifacts = True
    args.ferroprint = True


def _statechart_root() -> Path:
    """Use wheel resources when installed, or the integration in a source checkout."""
    package_dir = Path(__file__).resolve().parent
    bundled = package_dir / "_statechart"
    if bundled.is_dir():
        return bundled
    return package_dir.parents[1] / "integrations" / "statechart"


def run_statechart_mode(args: argparse.Namespace) -> int:
    """Run the isolated TLA+/TLC workflow, preserving model-check verdict codes.

    Return 0 when rules hold, 1 when TLC finds violations, and 2 for a
    model-checking or rendering error. The upstream wrapper owns model
    verification, report generation and CSS-based error-path highlighting.
    """
    integration = _statechart_root()
    checker = integration / "scripts" / "statechart"
    if not checker.is_file():
        raise FileNotFoundError(f"Statechart runtime missing: {checker}")
    spec = Path(args.spec).resolve()
    if not spec.is_file():
        raise FileNotFoundError(f"TLA+ specification missing: {spec}")
    out = Path(args.out).resolve() if args.out else spec.with_name(f"{spec.stem}-chart")
    cmd = ["bash", str(checker), str(spec)]
    if args.config:
        cmd.extend(["--config", str(Path(args.config).resolve())])
    if args.view:
        cmd.extend(["--view", str(Path(args.view).resolve())])
    cmd.extend(["--out", str(out)])

    code = subprocess.run(cmd, check=False).returncode
    if code not in (0, 1):
        return code if code > 1 else 2

    if args.render:
        chart = out / "chart.mmd"
        if chart.is_file():
            render_cmd = ["bash", str(integration / "scripts" / "render")]
            if args.render == "png":
                render_cmd.append("--png")
            render_cmd.append(str(chart))
            if subprocess.run(render_cmd, check=False).returncode != 0:
                return 2
        else:
            print(f"No chart.mmd generated at {out}; see report.md for state budget or other limits.")

    print(f"TLC verdict exit code: {code} (0=all checked rules hold, 1=rule violation)")
    print(f"Statechart report: {out / 'report.md'}")
    return code


def run_mermaid_mode(args: argparse.Namespace) -> None:
    """Render user-authored Mermaid without invoking infrastructure collectors.

    Stage the source and all requested images together. A failed render leaves no
    newly published artifacts, and the source shares a directory with images for
    both native and container-based Mermaid runtimes.
    """
    input_path = Path(args.input).resolve()
    if not input_path.is_file():
        raise FileNotFoundError(f"Mermaid input not found: {input_path}")
    mermaid_source = extract_mermaid_block(input_path.read_text(encoding="utf-8"))
    if not mermaid_source:
        raise ValueError(f"Mermaid source is empty: {input_path}")

    output_prefix = _resolve_output_prefix(args.output or input_path.stem, args.out_dir)
    formats = list(dict.fromkeys(args.format or ["svg", "png"]))
    with TemporaryDirectory(prefix=".diagram-gen-", dir=output_prefix.parent) as staging_dir:
        stage_prefix = Path(staging_dir) / output_prefix.name
        source_path = Path(f"{stage_prefix}.mmd")
        source_path.write_text(mermaid_source.rstrip() + "\n", encoding="utf-8")

        rendered = []
        for fmt in formats:
            image_path = Path(f"{stage_prefix}.{fmt}")
            render_mermaid_image(
                source_path,
                image_path,
                image=args.mermaid_image,
                background=args.mermaid_background,
                theme=args.mermaid_theme,
                runtime=args.mermaid_runtime,
                container_engine=args.container_engine,
            )
            if not image_path.is_file() or image_path.stat().st_size == 0:
                raise RuntimeError(f"Mermaid renderer did not produce a nonempty {fmt} image")
            rendered.append(image_path)

        for staged in [source_path, *rendered]:
            destination = Path(f"{output_prefix}{staged.suffix}")
            staged.replace(destination)
            print(f"Wrote {destination}")


def run_spec_mode(args: argparse.Namespace) -> None:
    spec_path = Path(args.spec).resolve()
    state_spec = _load_validated_spec(spec_path, state=args.state)
    _print_spec_counts(f"Spec valid: {spec_path}", state_spec)
    if args.check:
        return

    output_prefix = _resolve_output_prefix(args.output, args.out_dir)
    for output_format in _requested_formats(args):
        output = render_spec_diagram(
            state_spec,
            output_prefix,
            output_format=output_format,
            direction=args.direction,
        )
        print(f"Diagram generated: {output}")


def run_python_mode(args: argparse.Namespace) -> None:
    from .python_authoring import render_python_script

    result = render_python_script(Path(args.script), _resolve_output_prefix(args.output, args.out_dir), formats=_requested_formats(args), timeout=args.timeout)
    if result.get("stdout"):
        print(result["stdout"], end="" if result["stdout"].endswith("\n") else "\n")
    for diagram in result["diagrams"]:
        print(f"{diagram['name']}: Nodes: {diagram['nodes']} | Edges: {diagram['edges']}")
        for path in diagram["paths"]:
            print(f"Diagram generated: {path}")


def _find_spec_files(root: Path, patterns: list[str], recursive: bool) -> list[Path]:
    finder = root.rglob if recursive else root.glob
    return sorted({path.resolve() for pattern in patterns for path in finder(pattern) if path.is_file()})


def run_spec_batch_mode(args: argparse.Namespace) -> None:
    spec_root = Path(args.spec_dir).resolve()
    if not spec_root.is_dir():
        raise ValueError(f"Spec directory does not exist: {spec_root}")

    patterns = args.pattern or ["*.yaml", "*.yml", "*.json"]
    spec_paths = _find_spec_files(spec_root, patterns, args.recursive)
    if not spec_paths:
        raise ValueError(f"No specs matched in {spec_root}: {', '.join(patterns)}")

    output_root = Path(args.out_dir).resolve()
    totals = {"nodes": 0, "edges": 0, "clusters": 0}
    artifact_count = 0
    formats = _requested_formats(args)
    loaded_specs: list[tuple[Path, dict]] = []
    output_sources: dict[Path, Path] = {}

    for index, spec_path in enumerate(spec_paths, start=1):
        relative_path = spec_path.relative_to(spec_root)
        output_relative = relative_path.with_suffix("")
        if output_relative in output_sources:
            raise ValueError(
                f"Specs '{output_sources[output_relative]}' and '{relative_path}' "
                f"would both render to '{output_relative}'. Rename one spec or narrow --pattern."
            )
        output_sources[output_relative] = relative_path

        state_spec = _load_validated_spec(spec_path, state=args.state)
        loaded_specs.append((output_relative, state_spec))
        _print_spec_counts(f"[{index}/{len(spec_paths)}] Valid: {relative_path}", state_spec)
        counts = spec_counts(state_spec)
        for key in totals:
            totals[key] += counts[key]

    if not args.check:
        for output_relative, state_spec in loaded_specs:
            output_prefix = output_root / output_relative
            for output_format in formats:
                output = render_spec_diagram(
                    state_spec,
                    output_prefix,
                    output_format=output_format,
                    direction=args.direction,
                )
                artifact_count += 1
                print(f"Diagram generated: {output}")

    print(
        f"Specs: {len(spec_paths)} | Nodes: {totals['nodes']} | Edges: {totals['edges']} | "
        f"Clusters: {totals['clusters']} | Artifacts: {artifact_count}"
    )


def run_icons_mode(args: argparse.Namespace) -> None:
    icons = list_icon_catalog(search=args.search, provider=args.provider)
    if args.json:
        print(
            json.dumps(
                [
                    {
                        "name": icon.name,
                        "path": icon.path,
                        "provider": icon.provider,
                        "category": icon.category,
                    }
                    for icon in icons
                ],
                indent=2,
            )
        )
        return

    for icon in icons:
        print(f"{icon.name}\t{icon.path}")
    print(f"Icons: {len(icons)}")


def run_compare_mode(args: argparse.Namespace) -> None:
    if args.spec:
        root_spec = load_data_file(Path(args.spec))
        if "states" not in root_spec:
            raise ValueError("--spec compare mode requires a 'states' object with 'current' and 'future'.")
        current_spec = normalize_state_spec(root_spec, state="current")
        future_spec = normalize_state_spec(root_spec, state="future")
    else:
        if not args.current or not args.future:
            raise ValueError("Provide either --spec or both --current and --future.")
        current_spec = normalize_state_spec(load_data_file(Path(args.current)))
        future_spec = normalize_state_spec(load_data_file(Path(args.future)))

    validate_spec(current_spec)
    validate_spec(future_spec)
    output_prefix = _resolve_output_prefix(args.output_prefix, args.out_dir)
    current_prefix = output_prefix.parent / f"{output_prefix.name}_current"
    future_prefix = output_prefix.parent / f"{output_prefix.name}_future"

    for fmt in _requested_formats(args):
        for name, spec, prefix in (
            ("Current", current_spec, current_prefix),
            ("Future", future_spec, future_prefix),
        ):
            path = render_spec_diagram(spec, prefix, output_format=fmt, direction=args.direction)
            print(f"{name} diagram: {path}")

    summary = compare_specs(current_spec, future_spec)
    summary_md = output_prefix.parent / f"{output_prefix.name}_diff.md"
    summary_json = output_prefix.parent / f"{output_prefix.name}_diff.json"
    write_compare_summary(summary, summary_md)
    summary_json.write_text(json.dumps(summary, indent=2), encoding="utf-8")

    print(f"Diff summary: {summary_md}")
    print(f"Diff JSON: {summary_json}")


def run_aws_boto3_mode(args: argparse.Namespace) -> None:
    try:
        import botocore.session  # type: ignore
    except Exception as exc:
        raise RuntimeError(
            "AWS boto3 mode requires botocore/boto3. Install with: uv add boto3"
        ) from exc

    try:
        from . import aws_boto3_mode as aws
    except Exception as exc:
        raise RuntimeError(
            "AWS boto3 mode requires the diagrams package and Graphviz. "
            "Install with: uv add diagrams (and ensure `dot -V` works)."
        ) from exc

    target = aws.AwsImportTarget(args.profile, args.region)
    session = botocore.session.Session(profile=target.profile_name)

    account = aws.get_account(target, session)
    account_aliases = aws.get_account_aliases(target, session)
    if not account:
        raise RuntimeError("Could not get AWS account info. Verify AWS profile and region.")

    print(f"Account: {account}")
    if account_aliases:
        print(f"Aliases: {', '.join(account_aliases)}")

    region_resources = aws.create_json(session, target)
    account_resources = aws.get_account_resources(session, target)

    data = {
        "accounts": [
            {
                "accountId": account,
                "accountAliases": account_aliases,
                "resources": account_resources,
                "regions": [{"regionId": target.region, "resources": region_resources}],
            }
        ]
    }

    if args.export_json:
        export_path = _resolve_output_file(args.export_json, args.out_dir)
        export_path.write_text(
            json.dumps(data, indent=2, cls=aws.DateTimeEncoder),
            encoding="utf-8",
        )
        print(f"AWS snapshot written to {export_path}")

    if getattr(aws, "ERRORS", None):
        print("Collection blind spots (partial AWS API failures):")
        for error in aws.ERRORS:
            print(f"- {error}")

    filtered = aws.filter_resources_by_tag(data, args.tag)
    output_prefix = _resolve_output_prefix(args.output, args.out_dir)
    aws.generate_diagram(
        filtered_resources=filtered,
        output_file=str(output_prefix),
        keyword=args.tag,
        output_format="dot" if args.format == "drawio" else args.format,
        direction_override=args.direction,
    )
    if args.format == "drawio":
        from .renderers.drawio import export_dot_to_drawio

        exported = export_dot_to_drawio(Path(f"{output_prefix}.dot"), Path(f"{output_prefix}.drawio"))
        print(f"Wrote {exported}")

    # Also produce standard GraphData artifacts (JSON + Mermaid)
    graph = dedupe_graph(aws.boto3_to_graph_data(filtered, args.profile, args.region))
    json_path = output_prefix.parent / f"{output_prefix.name}.graph.json"
    mermaid_path = output_prefix.parent / f"{output_prefix.name}.mmd"
    visible, warnings = graph_for_rendering(graph)
    if warnings:
        graph.metadata["omitted_diagram_edges"] = len(warnings)
    render_json(graph, json_path)
    render_mermaid(visible, mermaid_path, direction=args.direction or "LR")
    print(f"Wrote {json_path}")
    print(f"Wrote {mermaid_path}")
    print(f"Nodes: {len(graph.nodes)} | Edges: {len(graph.edges)}")

    # Emit blind spots report
    bs_report = collect_blind_spots(errors=list(getattr(aws, "ERRORS", [])), warnings=warnings)
    bs_json = output_prefix.parent / f"{output_prefix.name}.blindspots.json"
    bs_md = output_prefix.parent / f"{output_prefix.name}.blindspots.md"
    write_blind_spots_json(bs_report, bs_json)
    write_blind_spots_md(bs_report, bs_md)
    if bs_report["has_blind_spots"]:
        print(f"Wrote {bs_json}")
        print(f"Wrote {bs_md}")


def run_k8s_discover_mode(args: argparse.Namespace) -> None:
    spec = generate_namespace_spec(
        namespace=args.namespace,
        context=args.context,
        title=args.title,
        direction=args.direction,
    )

    if args.export_spec:
        spec_path = _resolve_output_file(args.export_spec, args.out_dir)
        _write_data_file(spec, spec_path)
        print(f"Spec written to {spec_path}")

    output_prefix = _resolve_output_prefix(args.output, args.out_dir)
    output = render_spec_diagram(spec, output_prefix, output_format=args.format)
    print(f"Diagram generated: {output}")


def run_k8s_annotate_mode(args: argparse.Namespace) -> None:
    spec = load_data_file(Path(args.spec))
    state_spec = normalize_state_spec(spec, state=args.state)

    namespaces = None
    if args.namespaces:
        namespaces = [name.strip() for name in args.namespaces.split(",") if name.strip()]

    annotated = annotate_spec(state_spec, namespaces=namespaces, context=args.context)

    if args.export_spec:
        spec_path = _resolve_output_file(args.export_spec, args.out_dir)
        _write_data_file(annotated, spec_path)
        print(f"Annotated spec written to {spec_path}")

    output_prefix = _resolve_output_prefix(args.output, args.out_dir)
    output = render_spec_diagram(annotated, output_prefix, output_format=args.format, direction=args.direction)
    print(f"Diagram generated: {output}")


def run_k8s_summarize_mode(args: argparse.Namespace) -> None:
    namespaces = [name.strip() for name in args.namespaces.split(",") if name.strip()]
    for namespace in namespaces:
        print(json.dumps(summarize_namespace(namespace, context=args.context), indent=2))


def main() -> None:
    argv = sys.argv[1:]

    if argv and argv[0] in COMPOSITE_COMMANDS:
        composite_args = build_composite_parser().parse_args(argv)
        try:
            status = composite_args.func(composite_args)
            if composite_args.command == "statechart":
                raise SystemExit(status)
        except (RuntimeError, ValueError, OSError, subprocess.CalledProcessError) as exc:
            if composite_args.command == "statechart":
                print(str(exc), file=sys.stderr)
                raise SystemExit(2) from exc
            raise SystemExit(str(exc)) from exc
        return

    args = build_parser().parse_args(argv)
    _apply_review_bundle(args)
    root = Path(args.root).resolve()
    out_dir = Path(args.out_dir).resolve()

    sources = set(args.source or [])
    if args.helm_chart:
        sources.add("kubernetes")

    discovered = {"json": [], "tf": [], "tfstate": [], "tfjson": [], "k8s": []}
    if args.discover:
        discovered = discover_files(root, output_dir=out_dir)
        if discovered["json"]:
            sources.add("json")
        if discovered["tf"] or discovered["tfstate"] or discovered["tfjson"]:
            sources.add("terraform")
        if discovered["k8s"]:
            sources.add("kubernetes")

    if not sources:
        raise SystemExit("No sources selected. Use --source ... or --discover")

    graphs: list[GraphData] = []
    blind_spot_errors: list[str] = []
    blind_spot_empty: list[str] = []

    if "aws" in sources:
        try:
            g = collect_from_aws_cli(profile=args.profile, region=args.region)
            if not g.nodes:
                blind_spot_empty.append("aws: no resources discovered")
            graphs.append(g)
        except Exception as exc:
            blind_spot_errors.append(f"aws: {exc}")

    if "json" in sources:
        json_files = [Path(path).resolve() for path in args.json] or discovered["json"]
        if json_files:
            try:
                g = collect_from_json(json_files)
                if not g.nodes:
                    blind_spot_empty.append("json: no nodes produced")
                graphs.append(g)
            except Exception as exc:
                blind_spot_errors.append(f"json: {exc}")

    if "terraform" in sources:
        tf_files = [Path(path).resolve() for path in args.terraform] or (discovered["tf"] + discovered["tfstate"] + discovered["tfjson"])
        if tf_files:
            try:
                g = collect_from_terraform(tf_files)
                if not g.nodes:
                    blind_spot_empty.append("terraform: no resources found")
                graphs.append(g)
            except Exception as exc:
                blind_spot_errors.append(f"terraform: {exc}")

    if "kubernetes" in sources:
        k8s_files = [Path(path).resolve() for path in args.k8s] or discovered["k8s"]
        helm_charts = [Path(path).resolve() for path in args.helm_chart]
        helm_values = [Path(path).resolve() for path in args.helm_values]

        helm_docs = []
        if helm_charts:
            try:
                helm_docs = collect_from_helm_charts(
                    chart_paths=helm_charts,
                    values_files=helm_values,
                    namespace=args.helm_namespace,
                    release_prefix=args.helm_release_prefix,
                )
            except Exception as exc:
                blind_spot_errors.append(f"helm: {exc}")

        try:
            g = collect_from_kubernetes(
                k8s_files,
                use_live_cluster=args.live_k8s,
                extra_docs=helm_docs,
            )
            if not g.nodes:
                blind_spot_empty.append("kubernetes: no resources found")
            graphs.append(g)
        except Exception as exc:
            blind_spot_errors.append(f"kubernetes: {exc}")

    if not graphs:
        for error in blind_spot_errors:
            print(error, file=sys.stderr)
        raise SystemExit("No data collected from selected sources")

    merged = _merge_graphs(graphs)
    visible, missing = graph_for_rendering(merged)
    if missing:
        merged.metadata["omitted_diagram_edges"] = len(missing)
        print(f"Missing endpoints: {len(missing)} edge(s) only in graph JSON", file=sys.stderr)

    artifact_dir = out_dir / args.name if (args.artifact_folder or args.zip_artifacts) else out_dir
    json_path = artifact_dir / f"{args.name}.graph.json"
    mermaid_path = artifact_dir / f"{args.name}.mmd"

    render_json(merged, json_path)
    render_mermaid(visible, mermaid_path, direction=args.direction)
    ferroprint_path = None
    if args.ferroprint:
        try:
            ferroprint_path = render_ferroprint(
                visible,
                artifact_dir / f"{args.name}.ferroprint.json",
                name=args.name,
                direction=args.direction,
            )
        except ValueError as exc:
            raise SystemExit(str(exc)) from exc

    rendered_images: list[Path] = []
    rendered_diagrams: list[Path] = []
    try:
        if args.svg:
            rendered_images.append(
                render_mermaid_image(
                    mermaid_path,
                    artifact_dir / f"{args.name}.svg",
                    image=args.mermaid_image,
                    background=args.mermaid_background,
                    theme=args.mermaid_theme,
                    runtime=args.mermaid_runtime,
                    container_engine=args.container_engine,
                )
            )

        if args.png:
            rendered_images.append(
                render_mermaid_image(
                    mermaid_path,
                    artifact_dir / f"{args.name}.png",
                    image=args.mermaid_image,
                    background=args.mermaid_background,
                    theme=args.mermaid_theme,
                    runtime=args.mermaid_runtime,
                    container_engine=args.container_engine,
                )
            )

        for output_format in args.diagram_format or []:
            rendered_diagrams.append(
                render_with_diagrams(
                    visible,
                    artifact_dir / f"{args.name}.diagram",
                    output_format=output_format,
                    direction=args.direction,
                    title=args.diagram_title,
                    wrap_width=args.diagram_wrap_width,
                    icon_layout=args.diagram_icon_layout,
                    icon_size=args.diagram_icon_size,
                )
            )
    except (RuntimeError, ValueError) as exc:
        raise SystemExit(str(exc)) from exc

    print(f"Wrote {json_path}")
    print(f"Wrote {mermaid_path}")
    if ferroprint_path is not None:
        print(f"Wrote {ferroprint_path}")
    for image_path in rendered_images:
        print(f"Wrote {image_path}")
    for diagram_path in rendered_diagrams:
        print(f"Wrote {diagram_path}")
    if rendered_diagrams:
        unresolved_icons = unresolved_icon_nodes(merged)
        if unresolved_icons:
            print(f"Icon fallbacks: {len(unresolved_icons)} node(s) rendered without a specific icon")
            for unresolved in unresolved_icons:
                print(
                    f"- {unresolved['id']}: kind={unresolved['kind']!r}, "
                    f"label={unresolved['label']!r}"
                )
    warnings = [f"{g.metadata.get('source', 'unknown')}: {warning}" for g in graphs for warning in g.metadata.get("warnings", [])]
    warnings.extend(missing)
    artifacts = [json_path, mermaid_path, *rendered_images, *rendered_diagrams]
    if ferroprint_path:
        artifacts.append(ferroprint_path)
    if "drawio" in (args.diagram_format or []):
        artifacts.append(artifact_dir / f"{args.name}.diagram.dot")
    bs_report = collect_blind_spots(errors=blind_spot_errors, empty_sources=blind_spot_empty, warnings=warnings)
    if bs_report["has_blind_spots"]:
        bs_json = artifact_dir / f"{args.name}.blindspots.json"
        bs_md = artifact_dir / f"{args.name}.blindspots.md"
        write_blind_spots_json(bs_report, bs_json)
        write_blind_spots_md(bs_report, bs_md)
        print(f"Wrote {bs_json}")
        print(f"Wrote {bs_md}")
        artifacts.extend([bs_json, bs_md])

    if args.zip_artifacts:
        # The output directory can also contain stale results or unrelated user files.
        archive = out_dir / f"{args.name}.zip"
        with zipfile.ZipFile(archive, "w", compression=zipfile.ZIP_DEFLATED) as bundle:
            for path in sorted(set(artifacts)):
                # A fixed timestamp keeps identical runs byte-for-byte comparable.
                info = zipfile.ZipInfo(path.name)
                info.compress_type = zipfile.ZIP_DEFLATED
                with bundle.open(info, "w") as target, path.open("rb") as source:
                    shutil.copyfileobj(source, target)
        print(f"Wrote {archive}")

    print(f"Nodes: {len(merged.nodes)} | Edges: {len(merged.edges)}")


if __name__ == "__main__":
    main()
