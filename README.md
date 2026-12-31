# Agent Diagrams Repo

`diagram-gen` turns infrastructure inventory, configuration files, and authored
designs into diagrams you can review in a pull request. It can also render
Mermaid directly or check a TLA+ model and draw its state transitions.

[**Browse 34 sample diagrams and charts**](https://anthonyrussano.github.io/diagram-generator/) · [Setup](#setup) · [Quick start](#quick-start) · [Collection state chart](#when-collection-can-continue) · [Statechart exit codes](#how-to-read-a-statechart-verdict)

## How diagram-gen works

Read each row from left to right. The [CLI](src/agent_diagrams/cli.py) selects
one workflow per run. Use the first row to combine multiple infrastructure
sources, or choose a subcommand for a specific input.

![Six CLI workflows connect inventory, architecture specs, Python, Mermaid and TLA+ models to their renderers and outputs.](docs/diagrams/architecture.svg)

The `k8s` row covers `discover` and `annotate`. For text-only results, use
`k8s summarize` for namespace JSON, `icons` for catalog searches, or
`spec --check` and `spec-batch --check` for validation.

[Diagram sources and regeneration instructions](docs/diagrams/README.md) · [Editable architecture](docs/diagrams/architecture.drawio)

<details>
<summary>Which Python modules implement these workflows?</summary>

Each arrow points from a module to one it imports. This view highlights the
inventory, graph, and rendering paths. The [import test](tests/test_readme_diagrams.py)
checks each displayed dependency against the Python source.

![The CLI imports collectors, normalization, spec workflows and renderers. The graph model is shared across the inventory and rendering paths.](docs/diagrams/modules.svg)

[Module map spec](docs/diagrams/modules.yaml) · [Editable module map](docs/diagrams/modules.drawio)

</details>

## Example gallery

[Browse the searchable gallery](https://anthonyrussano.github.io/diagram-generator/) or [view every example on GitHub](docs/gallery/README.md).
Each example includes its source, a preview and a command to reproduce it.
The examples use illustrative systems and data. The project diagrams describe this repository.

| [Checkout telemetry](examples/gallery/specs/telemetry.yaml) | [Order volume](examples/gallery/mermaid/traffic.mmd) | [Store conversion](examples/gallery/mermaid/visits.mmd) |
| --- | --- | --- |
| [![Service metrics, logs and traces](docs/gallery/assets/telemetry.png)](docs/gallery/assets/telemetry.svg) | [![Daily orders against a target](docs/gallery/assets/traffic.png)](docs/gallery/assets/traffic.png) | [![Visits through purchase or exit](docs/gallery/assets/visits.png)](docs/gallery/assets/visits.png) |

- [Architecture](docs/gallery/README.md#architecture) covers AWS, Azure, Google Cloud, a hybrid network, Python authoring and a before-and-after migration with a [change report](docs/gallery/assets/migration_diff.md).
- [Inventory](docs/gallery/README.md#inventory) includes Terraform, Kubernetes and graph JSON with editable draw.io and Ferroprint exports.
- [Software](docs/gallery/README.md#software), [charts](docs/gallery/README.md#charts) and [planning](docs/gallery/README.md#planning) show 17 Mermaid diagram types.
- [Project](docs/gallery/README.md#project) includes both TLA+ models and the architecture diagrams in this README.

## Design Goals

- Provide one CLI with deterministic outputs for people and agents.
- Combine independent collectors through a shared graph model.
- Preserve graph JSON and Mermaid source alongside optional image renders.
- Keep infrastructure collection read-only. Python authoring runs trusted code
  with the runtime user's permissions.

## Setup

Detailed setup docs:
- Humans: [docs/HUMAN_SETUP.md](docs/HUMAN_SETUP.md)
- Agents: [docs/AGENT_SETUP.md](docs/AGENT_SETUP.md)
- Containers (Podman, Docker, and GHCR): [docs/CONTAINERS.md](docs/CONTAINERS.md)
- Node icon catalog and resolution: [docs/ICONS.md](docs/ICONS.md)
- Architecture spec validation, batch rendering, and layout controls: [docs/SPECS.md](docs/SPECS.md)
- HCL, manifest relationships, Python authoring, and editable draw.io output: [docs/AUTHORING_AND_EXPORT.md](docs/AUTHORING_AND_EXPORT.md)
- gstack diagram skill comparison and roadmap: [docs/GSTACK_DIAGRAM_COMPARISON.md](docs/GSTACK_DIAGRAM_COMPARISON.md)
- Agent-facing reusable skill: [skills/diagram-generator/SKILL.md](skills/diagram-generator/SKILL.md)

Quick setup:

```bash
uv sync
```

Optional dependency for non-Mermaid rendering:

```bash
uv add diagrams
```

Optional dependency for richer boto3 AWS discovery mode:

```bash
uv add boto3 diagrams
# or from project extras:
uv sync --extra aws-boto3
```

## Agent-friendly review bundles

The [collectors](src/agent_diagrams/collectors.py) read AWS inventory, JSON
graphs, Terraform files (`.tf`, `.tfstate`, `.tf.json`), or Kubernetes
resources. The Kubernetes collector accepts manifests, `helm template` output,
and live data from `kubectl`. The CLI merges the returned graphs and
[deduplicates](src/agent_diagrams/normalize.py) nodes by ID and edges by
endpoints, relationship, and source.

![Collectors feed one GraphData model. JSON, Mermaid, Graphviz and Ferroprint use that graph. Only Mermaid images pass through the Mermaid CLI.](docs/diagrams/graph-icons.svg)

Dashed arrows show optional outputs and conditional reports. The default run
writes graph JSON and Mermaid source.

[YAML spec](docs/diagrams/graph-icons.yaml) · [Editable draw.io](docs/diagrams/graph-icons.drawio) · [Text-only version](docs/diagrams/graph.svg)

Add `--review-bundle` to package the sources, editable files, and previews
in a directory and ZIP. The SVG, PNG and draw.io files share the Graphviz layout.

```bash
./scripts/build-container.sh
./scripts/run-container.sh --source json \
  --json tests/snapshots/simple_graph.graph.json \
  --out-dir output --name system-overview --review-bundle
```

This writes `output/system-overview/system-overview.graph.json`,
`.mmd`, `.diagram.svg`, `.diagram.png`, `.diagram.drawio`, `.ferroprint.json` (plus the layout
`.dot` file) and `output/system-overview.zip`. You can combine
`--review-bundle` with existing source flags and other format options.
The source and editable scene are distinct: manual draw.io edits do not
change the original graph or Mermaid.

### When collection can continue

A failed source can leave gaps in a successful run. If any collector returns a
graph, even one with zero nodes, the CLI can continue. Check the
`.blindspots.md` or `.blindspots.json` report for errors, warnings, and empty
results. If no collector returns a graph, the run stops before writing a report.

The reported counts describe the canonical graph. When a relationship still
has a missing endpoint after merging, the CLI keeps it in graph JSON, reports
the gap, and omits that connection from the diagrams. The ZIP includes only
files produced by the current run. Use a fresh output directory to avoid
confusing older files with current results.

![Collection state chart showing early stops, partial output after an export failure, blind spot reporting, optional ZIP creation and final counts.](docs/diagrams/Collection.svg)

[Mermaid source](docs/diagrams/Collection.mmd) · [TLA+ model](docs/diagrams/Collection.tla)

### Rendering existing Mermaid

For a small flow or sequence diagram that starts as Mermaid rather than
infrastructure inventory, render directly from `.mmd` or a Markdown file
containing a fenced `mermaid` code block:

```bash
./scripts/run-container.sh mermaid --input examples/mermaid-flow.mmd \
  --out-dir output --output flow
# Produces flow.mmd, flow.svg, and flow.png (both images by default).
```

Specify `--format svg` or `--format png` to render just one image. Invalid
Mermaid fails the command rather than publishing a newly generated partial
artifact set. The direct Mermaid workflow does not generate a draw.io or
Excalidraw file; for editable architecture scenes use the graph/spec workflow.
Always inspect the generated preview and blind spots before publishing.

## One project for editor-ready diagrams and verified statecharts

This repository also accepts two optional workflows inspired by
[Ferroprint](https://github.com/anthonyrussano/ferroprint) and
[statechart-generator](https://github.com/anthonyrussano/statechart-generator).

`--ferroprint` adds a native, editable `.ferroprint.json` document from a
collected graph. The `--review-bundle` preset includes this file automatically,
together with the existing draw.io, Graphviz SVG/PNG and source outputs. Open
the JSON in Ferroprint's browser editor to adjust shapes and connectors. The
editor is **not embedded or installed** by this repository, and the exported
JSON contains generic shapes rather than inferred provider-specific icons.

```bash
./scripts/run-container.sh --source json \
  --json tests/snapshots/simple_graph.graph.json \
  --out-dir output --name editable --ferroprint
# output/editable.ferroprint.json
```

The **statechart** command uses the pinned MIT-licensed engine in
`integrations/statechart/` to check a TLA+ model. The first command installs
and tests the optional runtime. The example then demonstrates a rule violation.

```bash
(cd integrations/statechart && ./scripts/bootstrap.sh && ./scripts/check.sh)
uv run diagram-gen statechart \
  --spec integrations/statechart/examples/group-provisioning/GroupProvisioning.tla \
  --config integrations/statechart/examples/group-provisioning/none.cfg \
  --view integrations/statechart/examples/group-provisioning/view.mjs \
  --out output/statechart-none --render svg
```

### How to read a statechart verdict

Exit **0** means the checked rules hold. Exit **1** means TLC found a
**modeled rule violation**. Read the counterexample in `report.md`. A tool
failure returns **2** or a higher runtime error code.

![The statechart command checks the model and optionally renders a chart with Pele. A skipped or successful render preserves the TLC verdict. Checker and renderer errors exit separately.](docs/diagrams/Verdict.svg)

[Mermaid source](docs/diagrams/Verdict.mmd) · [TLA+ model](docs/diagrams/Verdict.tla)

Both README state charts describe simplified models of the CLI. The
[model notes](docs/diagrams/README.md) explain what TLC checked and what the
models omit.

An optional `--render png` uses Chromium through Docker/Podman. Java, TLC
and Pele are not dependencies of normal infrastructure rendering.

See the [cross-repository comparison](docs/CONSOLIDATION_REVIEW.md) and
[integrated statechart guide](integrations/statechart/README.md) for the
capability matrix, provenance, setup, and remaining integration limits.

## Prerequisites

Base:
- `uv`
- Python 3.10+

Optional by feature:
- native `mmdc`, Docker, or Podman for Mermaid image rendering (`--svg` / `--png`)
- Graphviz (`dot`) + `python-diagrams` for non-Mermaid outputs (`--diagram-format`)
- `boto3`/`botocore` for `diagram-gen aws-boto3`

## Quick Start

Discover local files and build baseline artifacts:

```bash
uv run diagram-gen --discover --root infra --out-dir output --name account-snapshot
```

Keep the discovery root scoped to infrastructure inputs and separate from the output directory. Replace `infra` with the folder containing the JSON, Terraform, or Kubernetes files to scan.

Generate Mermaid image files with automatic native/Docker/Podman detection:

```bash
uv run diagram-gen --discover --root infra --out-dir output --name account-snapshot --svg --png
```

Force rootless Podman for Mermaid rendering:

```bash
uv run diagram-gen --discover --root infra --out-dir output --name account-snapshot \
  --svg --png --mermaid-runtime container --container-engine podman
```

Run the fully provisioned project container without installing AWS CLI, kubectl, Helm, Graphviz, or Mermaid CLI on the host:

```bash
podman build --file Containerfile --tag diagram-gen:local .
podman run --rm --userns=keep-id --volume "$PWD:/workspace:Z" \
  diagram-gen:local --source json --json tests/snapshots/simple_graph.graph.json \
  --out-dir output --name container-smoke --svg --png \
  --diagram-format svg --diagram-format png
```

Generate non-Mermaid architecture images:

```bash
uv run diagram-gen --discover --root infra --out-dir output --name account-snapshot --diagram-format svg --diagram-format png
```

### Icons with detailed descriptions

Give a node a short `label` and put its role, file names, or constraints in
`description`. Graphviz measures the full text and reserves separate space
for the icon. Use `icon_layout: above` for a vertical flow or `left` for a
row of services. The [architecture spec](docs/diagrams/architecture.yaml) and
[collector spec](docs/diagrams/graph-icons.yaml) demonstrate both layouts.

```yaml
icon_layout: above
icon_size: 46
wrap_width: 28
nodes:
  - id: graph
    label: Merged GraphData
    description: Unique nodes and edges
    icon: custom.workflow.GraphData
```

To adapt the collector diagram, render a copy with the repository container.

```bash
./scripts/run-container.sh icons --search workflow
./scripts/run-container.sh spec --spec docs/diagrams/graph-icons.yaml --check
./scripts/run-container.sh spec --spec docs/diagrams/graph-icons.yaml \
  --out-dir output --output collectors --format svg --format png --format drawio
```

Search more than 2,600 available technology and service icons:

```bash
uv run --extra render diagram-gen icons --search cloudflare
uv run --extra render diagram-gen icons --search supabase
uv run --extra render diagram-gen icons --provider programming
```

For graph JSON, set `attrs.icon` and a top-level node `description`. Graphviz
can also infer icons from node kinds, labels, and file extensions. Unresolved
icons are reported and the text remains visible. See
[docs/ICONS.md](docs/ICONS.md) for canonical names and JSON/YAML examples.

For collected graphs, tune the Graphviz layout with
`--diagram-icon-layout above|left`, `--diagram-icon-size` (48 points by default),
and `--diagram-wrap-width` (32 characters by default). These flags apply to
Graphviz and its draw.io export, including in a review bundle.

```bash
./scripts/run-container.sh --source terraform --terraform examples/terraform-hcl \
  --name terraform-review --review-bundle --diagram-icon-layout left \
  --diagram-icon-size 40 --diagram-wrap-width 30
```

Write artifacts into dedicated folder and zip:

```bash
uv run diagram-gen --discover --root infra --out-dir output --name account-snapshot --artifact-folder --zip-artifacts
```

Render from a hand-authored YAML/JSON architecture spec:

```bash
uv run diagram-gen spec --spec examples/spec-architecture.yaml --check
uv run diagram-gen spec --spec examples/spec-architecture.yaml \
  --output architecture --format svg --format png
```

Parse Terraform HCL and export editable draw.io alongside an image:

```bash
./scripts/run-container.sh --source terraform --terraform examples/terraform-hcl \
  --name terraform-example --diagram-format svg --diagram-format drawio
```

Render a trusted Python Diagrams script with loops and helper functions:

```bash
./scripts/run-container.sh python --script examples/python-architecture.py \
  --output python-example --format png --format drawio
```

Use `--format drawio` for spec, batch, comparison, and live workflows. See
[the authoring/export guide](docs/AUTHORING_AND_EXPORT.md) for Kubernetes
relationship coverage, editable export behavior, and Python execution details.

Validate or render a directory of specs in one deterministic batch:

```bash
uv run diagram-gen spec-batch --spec-dir specs --check
uv run diagram-gen spec-batch --spec-dir specs --out-dir output \
  --format svg --format png
```

Render current/future states and write a diff summary:

```bash
uv run diagram-gen compare --spec examples/gallery/migration.yaml --output-prefix migration --format png --format svg
```

Discover a live Kubernetes namespace into a spec and diagram:

```bash
uv run diagram-gen k8s discover --namespace posit-workbench --output wb-live --export-spec wb-live.yaml
```

Render a richer AWS account diagram using boto3 discovery:

```bash
uv run diagram-gen aws-boto3 --profile <aws-profile> --region us-east-1 --output aws-live --format png --export-json aws-live.json
```

## Outputs

- `output/<name>.graph.json`: canonical graph for downstream automation/review
- `output/<name>.mmd`: Mermaid diagram source
- `output/<name>.svg`: Mermaid SVG (`--svg`)
- `output/<name>.png`: Mermaid PNG (`--png`)
- `output/<name>.diagram.<fmt>`: non-Mermaid output (`--diagram-format`, repeatable)
- `output/<name>.diagram.drawio`: editable diagram (`--diagram-format drawio`), with a `.dot` intermediate
- `output/<name>/...`: optional artifact folder (`--artifact-folder`)
- `output/<name>.blindspots.json` and `.blindspots.md`: collection errors, warnings, or empty results when present
- `output/<name>.zip`: optional zip bundle (`--zip-artifacts`)
- `output/<output>.<fmt>`: spec-driven rendered diagram (`diagram-gen spec`)
- `output/<output>.<fmt>`: Python-authored diagram (`diagram-gen python`; additional diagrams use `-2`, `-3`, etc.)
- `output/<relative-spec-path>.<fmt>`: deterministic multi-spec output (`diagram-gen spec-batch`)
- `output/<prefix>_current.<fmt>`, `output/<prefix>_future.<fmt>`, `output/<prefix>_diff.md`, `output/<prefix>_diff.json` (`diagram-gen compare`)
- `output/<output>.<fmt>` plus optional exported spec (`diagram-gen k8s discover|annotate`)
- `output/<output>.graph.json`, `output/<output>.mmd`, `output/<output>.blindspots.json` (`diagram-gen aws-boto3`)

## Running Tests

```bash
uv sync --extra dev --extra render
uv run pytest tests/ -v
```

## Agent Workflow

See [AGENT_WORKFLOW.md](AGENT_WORKFLOW.md) for execution workflow and quality checks.

### Prompting an agent during an investigation or build

You can introduce this repository mid-session. Give the agent a short brief defining
what the diagram should explain, its audience, and whether it represents observed
reality, a proposed design, or a comparison. Ask it to read this repository's
instructions before using the generator.

Useful prompting habits:

1. **Distinguish current, proposed, and uncertain.** Use the latest findings rather
   than superseded hypotheses. During builds, distinguish implemented components
   from planned ones. Configuration declarations are not proof of runtime state.
2. **Give each diagram one main question.** “Show how requests reach the application”
   is a clearer brief than “diagram everything.” Topology, authentication,
   deployment, and failure recovery often deserve separate diagrams.
3. **Make arrows mean something explicit.** Terraform dependencies, network
   connections, ownership, and data flow are different relationships. Request
   meaningful labels and a legend when styles distinguish relationship types,
   uncertainty, or planned state.
4. **Keep editable source alongside the images.** Save the YAML/JSON spec or Python
   script and brief notes linking important claims to files, commands, or design
   decisions. Keep durable inputs outside disposable build folders. This helps
   later sessions resume without repeating discovery. [Official OpenAI guidance](https://developers.openai.com/cookbook/examples/codex/iterating-development-workflows-with-codex)
   likewise recommends preserving material context with evidence references.
5. **Require visual inspection.** A successful render confirms file generation.
   Ask the agent to open the PNG, check labels and arrow routing, and revise anything
   confusing before delivering it.

For session-based diagrams, prefer **YAML specs**: they are easy to review and adjust
as understanding changes. Use **collectors** for infrastructure extracted from HCL,
manifests, or live inventory; use **Python** when helpers, loops, or custom
composition materially simplify the diagram. The agent can choose the appropriate
mode under that guidance. Use `compare` for explicit current/future views.

Reusable request:

> Use `~/Projects/diagram-generator` to diagram **[the system or flow]** based on
> our latest findings and decisions in this session.
>
> Read its `AGENTS.md`, `AGENT_WORKFLOW.md`, and relevant authoring documentation first.
>
> The diagram should explain **[the main question]** for **[the intended audience]**.
> Represent **[current state / proposed design / current versus proposed]**.
> Distinguish confirmed facts, inferences, and planned components, and flag anything
> unresolved.
>
> Prefer a YAML spec unless another supported workflow is more suitable. Save the
> source and brief evidence/assumption notes alongside PNG, SVG, and draw.io outputs
> under **[destination]**.
>
> Follow the container workflow. Label relationships clearly, inspect the rendered
> PNG, and fix readability issues before finishing. Report the files produced and
> any meaningful limitations.

The expanded [agent prompt template](prompts/diagram_agent_prompt.md) includes
execution guidance and command examples for the supported authoring paths.

Two practical details afterward:

- **Regenerate from the saved source.** Manual draw.io edits do not flow back into
  YAML, JSON, or Python. Keep manually edited versions clearly named.
- **Review bundles before sharing.** Collector graph JSON can contain raw
  infrastructure attributes, including values absent from the visible diagram.

## Agent Contribution Rules

See [AGENTS.md](AGENTS.md) for coding and verification requirements.

## Feature Research

See [FEATURE_OPPORTUNITIES.md](docs/FEATURE_OPPORTUNITIES.md) for the source review
of Ansible Playbook Grapher, Ansible Inventory Grapher, and TerraVision. It records
potential collectors and presentation improvements, their integration tradeoffs,
and a suggested implementation order. These are proposals rather than supported
CLI features.
