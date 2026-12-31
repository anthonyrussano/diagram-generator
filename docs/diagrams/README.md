# README diagrams

The [project README](../../README.md) uses five self-contained SVGs.
Edit the YAML specs or the statechart models and views, then regenerate
the images from the repository root.

| View | Editable source | Implementation |
| --- | --- | --- |
| [CLI workflows](architecture.svg) · [PNG](architecture.png) · [draw.io](architecture.drawio) | [Architecture spec](architecture.yaml) | [Command dispatch](../../src/agent_diagrams/cli.py) and [spec workflows](../../src/agent_diagrams/spec_workflows.py) |
| [Selected Python imports](modules.svg) · [PNG](modules.png) · [draw.io](modules.drawio) | [Module spec](modules.yaml) | [Import checks](../../tests/test_readme_diagrams.py) |
| [Infrastructure graph](graph-icons.svg) · [PNG](graph-icons.png) · [draw.io](graph-icons.drawio) | [Graph spec](graph-icons.yaml) | [Collectors](../../src/agent_diagrams/collectors.py), [graph model](../../src/agent_diagrams/model.py), [deduplication](../../src/agent_diagrams/normalize.py) and [renderers](../../src/agent_diagrams/renderers/) |
| [Collection](Collection.svg) · [Mermaid](Collection.mmd) | [Model](Collection.tla) · [Rules](Collection.cfg) · [View](Collection.mjs) | [Default CLI path](../../src/agent_diagrams/cli.py) and [blind spot reports](../../src/agent_diagrams/blind_spots.py) |
| [Statechart verdict](Verdict.svg) · [Mermaid](Verdict.mmd) | [Model](Verdict.tla) · [Rules](Verdict.cfg) · [View](Verdict.mjs) | [`run_statechart_mode`](../../src/agent_diagrams/cli.py), [integration](../../integrations/statechart/) and [CLI tests](../../tests/test_statechart_cli.py) |

## Architecture diagrams

The CLI view groups commands by how they produce diagrams. The module map
shows selected direct imports, including imports inside functions. Its arrows
point to dependencies. The infrastructure graph follows the flow of data.
The collection state chart shows the order in which the CLI writes files.

The [text-only view](graph.svg) ([YAML](graph.yaml), [PNG](graph.png)) uses
the same entities and relationships as the icon version. The container test
suite compares the topology and checks that each SVG render contains every
declared label, description, and icon. Inspect the PNGs for routing and spacing.

Render to a staging folder so that intermediate DOT files stay out of the
documentation. The final copy replaces generated diagrams. Save any manual
draw.io edits under separate names first.

```bash
./scripts/build-container.sh
./scripts/run-container.sh spec-batch --spec-dir docs/diagrams --check
./scripts/run-container.sh spec-batch --spec-dir docs/diagrams \
  --out-dir output/readme --format svg --format png --format drawio
cp output/readme/{architecture,graph-icons,graph,modules}.{svg,png} docs/diagrams/
cp output/readme/{architecture,graph-icons,modules}.drawio docs/diagrams/
```

## State charts

TLC checks two bounded models of the CLI. Each chart groups states with the
same visible phase and omits the self-loops at terminal states. The checks
apply to the models. They do not prove the Python implementation correct.

- **Collection** combines collector outcomes into two questions. Did any
  collector return a graph? Were there gaps? The rules require a graph before
  export, reports for gaps before archiving or finishing, and a ZIP only on
  request. The model includes optional export failure and assumes ordinary
  file writes and archiving succeed. It omits individual API calls.
- **Verdict** treats the checker and renderer as external processes. The
  rules require a chart and a render request before rendering, preserve
  the verdict on successful completion, and separate tool errors from
  verdicts. The model uses representative checker errors 2 and 127. It omits
  TLC internals and abstracts chart size limits as chart availability.

Use the [isolated statechart runtime](../../integrations/statechart/README.md).
Run the bootstrap once. Each rebuild uses a fresh directory so the checker
can keep its reports and original TLC output.

```bash
(cd integrations/statechart && ./scripts/bootstrap.sh && ./scripts/check.sh)
```

```bash
(
  set -e
  work=$(mktemp -d)
  echo "Reports and TLC logs in $work"
  for model in Collection Verdict; do
    src="docs/diagrams/$model"
    uv run --frozen diagram-gen statechart --spec "$src.tla" \
      --config "$src.cfg" --view "$src.mjs" --out "$work/$model" --render svg
    cp "$work/$model/chart.mmd" "$src.mmd"
    cp "$work/$model/chart.svg" "$src.svg"
  done
)
```

Both documentation models should exit 0. If a check fails, inspect
`report.md` and `tlc.out` in the printed directory before updating the chart.
