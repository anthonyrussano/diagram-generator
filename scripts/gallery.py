"""Build the GitHub and Pages indexes from the same list of worked examples."""

import argparse
from html import escape
from pathlib import Path
from string import Template

ROOT = Path(__file__).resolve().parents[1]
REPO = "https://github.com/anthonyrussano/diagram-generator"
GALLERY = "https://anthonyrussano.github.io/diagram-generator/"
FORMATS = "--format svg --format png --format drawio"

# Group, file stem, diagram type, title, reading guide.
EXAMPLES = [
    ("Architecture", "warehouse", "Google Cloud", "Retail data warehouse",
     "Follow live orders and nightly stock snapshots into the same BigQuery report."),
    ("Architecture", "telemetry", "Observability", "Checkout telemetry",
     "Trace scrape requests, log pushes and span exports. Arrows point from the caller to the receiver."),
    ("Architecture", "photo-pipeline", "AWS", "Photo processing",
     "Follow S3 uploads through SQS and Lambda. The dashed path catches failed requests."),
    ("Architecture", "network", "Hybrid network", "Office to cloud",
     "Read nested network boundaries, a two-way VPN and a one-way database connection."),
    ("Architecture", "azure-invoices", "Azure", "Invoice intake",
     "Track a blob event through validation to SQL storage or a manual review queue."),
    ("Architecture", "workers", "Python", "Worker pool",
     "Generate three workers in a loop and label their queries to PostgreSQL."),
    ("Architecture", "migration_current", "Comparison · Before", "Inline report generation",
     "The caller waits while the API creates a PDF. Compare the connections in the change report."),
    ("Architecture", "migration_future", "Comparison · After", "Queued report generation",
     "The API returns a job ID. A queue and a worker move PDF generation out of the request."),
    ("Inventory", "kubernetes", "Kubernetes YAML", "Web workload",
     "Follow the ingress route, service selector, scaling target and configuration references."),
    ("Inventory", "terraform", "Terraform HCL", "Instance dependencies",
     "Separate the explicit VPC dependency from references to the subnet and machine image."),
    ("Inventory", "backup", "Graph JSON", "Backup verification",
     "Start with a declared graph of exports, replicated objects and failure notifications."),
    ("Software", "checkout", "Sequence", "Checkout authorization",
     "Compare order confirmation with the release of reserved stock after a decline."),
    ("Software", "library", "Entity relationship", "Library loans",
     "Distinguish titles from physical copies and connect authors to books through credits."),
    ("Software", "exporters", "UML class", "Export interfaces",
     "Model composition and two implementations of a hypothetical exporter interface."),
    ("Software", "deploy", "Flowchart", "Canary rollout",
     "Check errors at 5% of traffic and latency at 50%. Both failure paths roll back."),
    ("Software", "delivery", "State machine", "Parcel delivery",
     "Distinguish cancellation, delivery and return. A missed delivery can trigger another attempt."),
    ("Software", "branches", "Git graph", "Hotfix during feature work",
     "Merge a fix into main and bring the patch into the feature before release."),
    ("Software", "message", "Packet", "Sensor frame",
     "Read the field widths and bit offsets of a fictional 96-bit message."),
    ("Charts", "traffic", "Bars and line", "Daily order volume",
     "Compare the bars with the target line at 150 orders. Thursday and Friday exceed it."),
    ("Charts", "visits", "Sankey", "Store conversion",
     "Follow 1,000 visits through the store. The widths show how 240 visits become purchases."),
    ("Charts", "budget", "Pie", "Infrastructure spend",
     "Break a sample $1,000 monthly budget into five categories. Compute accounts for 42%."),
    ("Charts", "scorecard", "Radar", "Service scorecard",
     "Compare two sets of scores on a five-point scale. Higher scores are better on every axis."),
    ("Charts", "prioritization", "Quadrant", "Backlog priorities",
     "Place work by relative impact and effort. Start with the high-impact items on the left."),
    ("Planning", "release", "Gantt", "Search rollout",
     "Schedule concurrent client and index work. Load testing waits for both tasks."),
    ("Planning", "incident", "Timeline", "Latency incident",
     "Walk through detection, mitigation and verification over 36 minutes."),
    ("Planning", "onboarding", "User journey", "First project setup",
     "Compare the developer and reviewer experience. Installation has the lowest rating."),
    ("Planning", "discovery", "Mind map", "Service review",
     "Organize review questions under availability, performance, operations and data."),
    ("Planning", "sprint", "Kanban", "Documentation sprint",
     "Group seven tasks by status from ready through review to done."),
    ("Project", "architecture", "CLI architecture", "Six diagram workflows",
     "Match each input to the command, renderer and files it produces."),
    ("Project", "modules", "Module map", "Python imports",
     "Follow selected direct imports. Tests check these arrows against the source code."),
    ("Project", "graph-icons", "Icon layout", "Inventory pipeline",
     "See how four inputs merge into a shared graph, reports and optional exports."),
    ("Project", "graph", "Text layout", "Inventory without icons",
     "Compare the same inventory pipeline using colored boxes and multiline labels."),
    ("Project", "Collection", "TLA+ statechart", "Partial collection",
     "Explore a bounded model of collection failures, reports and optional archives."),
    ("Project", "Verdict", "TLA+ statechart", "Model checker verdicts",
     "See how the CLI handles checker outcomes and rendering errors in a bounded model."),
]

COLLECTORS = {
    "terraform": ("examples/terraform-hcl/main.tf", "--source terraform --terraform examples/terraform-hcl --diagram-icon-layout left"),
    "kubernetes": ("examples/k8s-relationships.yaml", "--source kubernetes --k8s examples/k8s-relationships.yaml"),
    "backup": ("examples/gallery/backup.json", "--source json --json examples/gallery/backup.json"),
}


def recipe(group, name):
    """Return source, command, preview and related files, relative to the repository."""
    base = f"docs/gallery/assets/{name}"
    cli = "./scripts/run-container.sh"
    files = {}
    if group == "Project":
        base = f"docs/diagrams/{name}"
        if name in ("Collection", "Verdict"):
            command = (f"uv run --frozen diagram-gen statechart --spec {base}.tla "
                       f"--config {base}.cfg --view {base}.mjs --out output/{name} --render svg")
            return f"{base}.tla", command, f"{base}.svg", {
                "SVG": f"{base}.svg", "Config": f"{base}.cfg", "View": f"{base}.mjs", "Mermaid": f"{base}.mmd"}
        source = f"{base}.yaml"
        command = f"{cli} spec --spec {source} --output {name} {FORMATS}"
    elif name in COLLECTORS:
        source, args = COLLECTORS[name]
        command = f"{cli} {args} --name {name} --review-bundle"
        files = {"Graph": f"{base}.graph.json", "Ferroprint": f"{base}.ferroprint.json", "Mermaid": f"{base}.mmd"}
    elif name == "workers":
        source = "examples/python-architecture.py"
        command = f"{cli} python --script {source} --output workers {FORMATS}"
    elif name.startswith("migration_"):
        source = "examples/gallery/migration.yaml"
        command = f"{cli} compare --spec {source} --output-prefix migration {FORMATS}"
        files = {"Changes": "docs/gallery/assets/migration_diff.md", "Diff JSON": "docs/gallery/assets/migration_diff.json"}
    elif group == "Architecture":
        source = f"examples/gallery/specs/{name}.yaml"
        command = f"{cli} spec --spec {source} --output {name} {FORMATS}"
    else:
        source = f"examples/gallery/mermaid/{name}.mmd"
        command = f"{cli} mermaid --input {source} --mermaid-background white"
        return source, command, f"{base}.png", {"PNG": f"{base}.png"}
    images = {"SVG": f"{base}.svg", "PNG": f"{base}.png"}
    if name != "graph":
        images["draw.io"] = f"{base}.drawio"
    return source, command, f"{base}.png", {**images, **files}


def build():
    groups = list(dict.fromkeys(item[0] for item in EXAMPLES))
    cards = []
    md = [
        "# Diagram gallery", "",
        f"[Browse all {len(EXAMPLES)} examples]({GALLERY}) · [Project README](../../README.md)", "",
        "The architecture, inventory and chart examples use illustrative systems and data. "
        "The project section documents diagram-gen itself. Open an image to see it at full size.", "",
        "Run `./scripts/build-container.sh` from the repository root before using the commands. "
        "Only run Python examples you trust. The TLA+ examples use the "
        "[separate statechart setup](../diagrams/README.md#state-charts).", "",
        " · ".join(f"[{g}](#{g.lower()})" for g in groups), "",
        "To rebuild the gallery, run `./scripts/render-gallery.sh`. It stages the examples under "
        "`output/` and updates the assets and both indexes. The [project diagrams](../diagrams/README.md) "
        "have their own regeneration steps. Edit `scripts/gallery.py` to change the catalog.", "",
    ]
    last = None
    seen = set()
    paths = set()
    for group, name, kind, title, guide in EXAMPLES:
        if name in seen:
            raise ValueError(f"Repeated gallery ID {name}")
        seen.add(name)
        source, command, preview, outputs = recipe(group, name)
        links = {"Source": source, **outputs}
        paths.update([preview, *links.values()])
        if group != last:
            md.extend([f"## {group}", ""])
            last = group
        md.extend([f"### {title}", "", f"**{kind}** · {guide}", "",
                   f"![{title}](../../{preview})", "",
                   " · ".join(f"[{label}](../../{path})" for label, path in links.items()), "",
                   "<details><summary>Reproduce</summary>", "", "```bash", command, "```", "", "</details>", ""])
        anchors = []
        for label, path in links.items():
            if label == "Source" or path.endswith((".md", ".mjs", ".cfg", ".mmd")):
                url = f"{REPO}/blob/main/{path}"
            else:
                url = path.removeprefix("docs/")
            download = " download" if path.endswith((".drawio", ".json")) else ""
            anchors.append(f'<a href="{url}"{download}>{label}</a>')
        image = preview.removeprefix("docs/")
        full = outputs.get("SVG", preview).removeprefix("docs/")
        cards.append(f'''<article id="{name}" data-group="{group}">
  <a class="preview" href="{full}"><img loading="lazy" src="{image}" alt="{escape(title)}"></a>
  <div class="body">
    <span>{escape(kind)}</span>
    <h2><a href="#{name}">{escape(title)}</a></h2>
    <p>{escape(guide)}</p>
    <div class="files">{" ".join(anchors)}</div>
    <details><summary>Reproduce</summary><pre><code>{escape(command)}</code></pre></details>
  </div>
</article>''')
    for path in paths:
        if not (ROOT / path).is_file() or not (ROOT / path).stat().st_size:
            raise ValueError(f"Missing gallery file {path}")
    for directory in ("docs/gallery/assets", "examples/gallery/mermaid", "examples/gallery/specs"):
        for item in (ROOT / directory).iterdir():
            if item.is_file() and str(item.relative_to(ROOT)) not in paths:
                raise ValueError(f"Unlisted gallery file {item}")
    filters = " ".join(f'<button type="button" aria-pressed="false">{g}</button>' for g in groups)
    template = Template((ROOT / "scripts/gallery.html").read_text())
    html = template.substitute(cards="\n".join(cards), filters=filters, count=len(cards), repo=REPO)
    return {"docs/gallery/README.md": "\n".join(md), "docs/index.html": html}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    for file, content in build().items():
        target = ROOT / file
        if args.check:
            if target.read_text() != content:
                raise SystemExit(f"Refresh {file} with python3 scripts/gallery.py")
        else:
            target.write_text(content)
    print(f"Gallery contains {len(EXAMPLES)} examples.")
