# Diagram gallery

[Browse all 34 examples](https://anthonyrussano.github.io/diagram-generator/) · [Project README](../../README.md)

The architecture, inventory and chart examples use illustrative systems and data. The project section documents diagram-gen itself. Open an image to see it at full size.

Run `./scripts/build-container.sh` from the repository root before using the commands. Only run Python examples you trust. The TLA+ examples use the [separate statechart setup](../diagrams/README.md#state-charts).

[Architecture](#architecture) · [Inventory](#inventory) · [Software](#software) · [Charts](#charts) · [Planning](#planning) · [Project](#project)

To rebuild the gallery, run `./scripts/render-gallery.sh`. It stages the examples under `output/` and updates the assets and both indexes. The [project diagrams](../diagrams/README.md) have their own regeneration steps. Edit `scripts/gallery.py` to change the catalog.

## Architecture

### Retail data warehouse

**Google Cloud** · Follow live orders and nightly stock snapshots into the same BigQuery report.

![Retail data warehouse](../../docs/gallery/assets/warehouse.png)

[Source](../../examples/gallery/specs/warehouse.yaml) · [SVG](../../docs/gallery/assets/warehouse.svg) · [PNG](../../docs/gallery/assets/warehouse.png) · [draw.io](../../docs/gallery/assets/warehouse.drawio)

<details><summary>Reproduce</summary>

```bash
./scripts/run-container.sh spec --spec examples/gallery/specs/warehouse.yaml --output warehouse --format svg --format png --format drawio
```

</details>

### Checkout telemetry

**Observability** · Trace scrape requests, log pushes and span exports. Arrows point from the caller to the receiver.

![Checkout telemetry](../../docs/gallery/assets/telemetry.png)

[Source](../../examples/gallery/specs/telemetry.yaml) · [SVG](../../docs/gallery/assets/telemetry.svg) · [PNG](../../docs/gallery/assets/telemetry.png) · [draw.io](../../docs/gallery/assets/telemetry.drawio)

<details><summary>Reproduce</summary>

```bash
./scripts/run-container.sh spec --spec examples/gallery/specs/telemetry.yaml --output telemetry --format svg --format png --format drawio
```

</details>

### Photo processing

**AWS** · Follow S3 uploads through SQS and Lambda. The dashed path catches failed requests.

![Photo processing](../../docs/gallery/assets/photo-pipeline.png)

[Source](../../examples/gallery/specs/photo-pipeline.yaml) · [SVG](../../docs/gallery/assets/photo-pipeline.svg) · [PNG](../../docs/gallery/assets/photo-pipeline.png) · [draw.io](../../docs/gallery/assets/photo-pipeline.drawio)

<details><summary>Reproduce</summary>

```bash
./scripts/run-container.sh spec --spec examples/gallery/specs/photo-pipeline.yaml --output photo-pipeline --format svg --format png --format drawio
```

</details>

### Office to cloud

**Hybrid network** · Read nested network boundaries, a two-way VPN and a one-way database connection.

![Office to cloud](../../docs/gallery/assets/network.png)

[Source](../../examples/gallery/specs/network.yaml) · [SVG](../../docs/gallery/assets/network.svg) · [PNG](../../docs/gallery/assets/network.png) · [draw.io](../../docs/gallery/assets/network.drawio)

<details><summary>Reproduce</summary>

```bash
./scripts/run-container.sh spec --spec examples/gallery/specs/network.yaml --output network --format svg --format png --format drawio
```

</details>

### Invoice intake

**Azure** · Track a blob event through validation to SQL storage or a manual review queue.

![Invoice intake](../../docs/gallery/assets/azure-invoices.png)

[Source](../../examples/gallery/specs/azure-invoices.yaml) · [SVG](../../docs/gallery/assets/azure-invoices.svg) · [PNG](../../docs/gallery/assets/azure-invoices.png) · [draw.io](../../docs/gallery/assets/azure-invoices.drawio)

<details><summary>Reproduce</summary>

```bash
./scripts/run-container.sh spec --spec examples/gallery/specs/azure-invoices.yaml --output azure-invoices --format svg --format png --format drawio
```

</details>

### Worker pool

**Python** · Generate three workers in a loop and label their queries to PostgreSQL.

![Worker pool](../../docs/gallery/assets/workers.png)

[Source](../../examples/python-architecture.py) · [SVG](../../docs/gallery/assets/workers.svg) · [PNG](../../docs/gallery/assets/workers.png) · [draw.io](../../docs/gallery/assets/workers.drawio)

<details><summary>Reproduce</summary>

```bash
./scripts/run-container.sh python --script examples/python-architecture.py --output workers --format svg --format png --format drawio
```

</details>

### Inline report generation

**Comparison · Before** · The caller waits while the API creates a PDF. Compare the connections in the change report.

![Inline report generation](../../docs/gallery/assets/migration_current.png)

[Source](../../examples/gallery/migration.yaml) · [SVG](../../docs/gallery/assets/migration_current.svg) · [PNG](../../docs/gallery/assets/migration_current.png) · [draw.io](../../docs/gallery/assets/migration_current.drawio) · [Changes](../../docs/gallery/assets/migration_diff.md) · [Diff JSON](../../docs/gallery/assets/migration_diff.json)

<details><summary>Reproduce</summary>

```bash
./scripts/run-container.sh compare --spec examples/gallery/migration.yaml --output-prefix migration --format svg --format png --format drawio
```

</details>

### Queued report generation

**Comparison · After** · The API returns a job ID. A queue and a worker move PDF generation out of the request.

![Queued report generation](../../docs/gallery/assets/migration_future.png)

[Source](../../examples/gallery/migration.yaml) · [SVG](../../docs/gallery/assets/migration_future.svg) · [PNG](../../docs/gallery/assets/migration_future.png) · [draw.io](../../docs/gallery/assets/migration_future.drawio) · [Changes](../../docs/gallery/assets/migration_diff.md) · [Diff JSON](../../docs/gallery/assets/migration_diff.json)

<details><summary>Reproduce</summary>

```bash
./scripts/run-container.sh compare --spec examples/gallery/migration.yaml --output-prefix migration --format svg --format png --format drawio
```

</details>

## Inventory

### Web workload

**Kubernetes YAML** · Follow the ingress route, service selector, scaling target and configuration references.

![Web workload](../../docs/gallery/assets/kubernetes.png)

[Source](../../examples/k8s-relationships.yaml) · [SVG](../../docs/gallery/assets/kubernetes.svg) · [PNG](../../docs/gallery/assets/kubernetes.png) · [draw.io](../../docs/gallery/assets/kubernetes.drawio) · [Graph](../../docs/gallery/assets/kubernetes.graph.json) · [Ferroprint](../../docs/gallery/assets/kubernetes.ferroprint.json) · [Mermaid](../../docs/gallery/assets/kubernetes.mmd)

<details><summary>Reproduce</summary>

```bash
./scripts/run-container.sh --source kubernetes --k8s examples/k8s-relationships.yaml --name kubernetes --review-bundle
```

</details>

### Instance dependencies

**Terraform HCL** · Separate the explicit VPC dependency from references to the subnet and machine image.

![Instance dependencies](../../docs/gallery/assets/terraform.png)

[Source](../../examples/terraform-hcl/main.tf) · [SVG](../../docs/gallery/assets/terraform.svg) · [PNG](../../docs/gallery/assets/terraform.png) · [draw.io](../../docs/gallery/assets/terraform.drawio) · [Graph](../../docs/gallery/assets/terraform.graph.json) · [Ferroprint](../../docs/gallery/assets/terraform.ferroprint.json) · [Mermaid](../../docs/gallery/assets/terraform.mmd)

<details><summary>Reproduce</summary>

```bash
./scripts/run-container.sh --source terraform --terraform examples/terraform-hcl --diagram-icon-layout left --name terraform --review-bundle
```

</details>

### Backup verification

**Graph JSON** · Start with a declared graph of exports, replicated objects and failure notifications.

![Backup verification](../../docs/gallery/assets/backup.png)

[Source](../../examples/gallery/backup.json) · [SVG](../../docs/gallery/assets/backup.svg) · [PNG](../../docs/gallery/assets/backup.png) · [draw.io](../../docs/gallery/assets/backup.drawio) · [Graph](../../docs/gallery/assets/backup.graph.json) · [Ferroprint](../../docs/gallery/assets/backup.ferroprint.json) · [Mermaid](../../docs/gallery/assets/backup.mmd)

<details><summary>Reproduce</summary>

```bash
./scripts/run-container.sh --source json --json examples/gallery/backup.json --name backup --review-bundle
```

</details>

## Software

### Checkout authorization

**Sequence** · Compare order confirmation with the release of reserved stock after a decline.

![Checkout authorization](../../docs/gallery/assets/checkout.png)

[Source](../../examples/gallery/mermaid/checkout.mmd) · [PNG](../../docs/gallery/assets/checkout.png)

<details><summary>Reproduce</summary>

```bash
./scripts/run-container.sh mermaid --input examples/gallery/mermaid/checkout.mmd --mermaid-background white
```

</details>

### Library loans

**Entity relationship** · Distinguish titles from physical copies and connect authors to books through credits.

![Library loans](../../docs/gallery/assets/library.png)

[Source](../../examples/gallery/mermaid/library.mmd) · [PNG](../../docs/gallery/assets/library.png)

<details><summary>Reproduce</summary>

```bash
./scripts/run-container.sh mermaid --input examples/gallery/mermaid/library.mmd --mermaid-background white
```

</details>

### Export interfaces

**UML class** · Model composition and two implementations of a hypothetical exporter interface.

![Export interfaces](../../docs/gallery/assets/exporters.png)

[Source](../../examples/gallery/mermaid/exporters.mmd) · [PNG](../../docs/gallery/assets/exporters.png)

<details><summary>Reproduce</summary>

```bash
./scripts/run-container.sh mermaid --input examples/gallery/mermaid/exporters.mmd --mermaid-background white
```

</details>

### Canary rollout

**Flowchart** · Check errors at 5% of traffic and latency at 50%. Both failure paths roll back.

![Canary rollout](../../docs/gallery/assets/deploy.png)

[Source](../../examples/gallery/mermaid/deploy.mmd) · [PNG](../../docs/gallery/assets/deploy.png)

<details><summary>Reproduce</summary>

```bash
./scripts/run-container.sh mermaid --input examples/gallery/mermaid/deploy.mmd --mermaid-background white
```

</details>

### Parcel delivery

**State machine** · Distinguish cancellation, delivery and return. A missed delivery can trigger another attempt.

![Parcel delivery](../../docs/gallery/assets/delivery.png)

[Source](../../examples/gallery/mermaid/delivery.mmd) · [PNG](../../docs/gallery/assets/delivery.png)

<details><summary>Reproduce</summary>

```bash
./scripts/run-container.sh mermaid --input examples/gallery/mermaid/delivery.mmd --mermaid-background white
```

</details>

### Hotfix during feature work

**Git graph** · Merge a fix into main and bring the patch into the feature before release.

![Hotfix during feature work](../../docs/gallery/assets/branches.png)

[Source](../../examples/gallery/mermaid/branches.mmd) · [PNG](../../docs/gallery/assets/branches.png)

<details><summary>Reproduce</summary>

```bash
./scripts/run-container.sh mermaid --input examples/gallery/mermaid/branches.mmd --mermaid-background white
```

</details>

### Sensor frame

**Packet** · Read the field widths and bit offsets of a fictional 96-bit message.

![Sensor frame](../../docs/gallery/assets/message.png)

[Source](../../examples/gallery/mermaid/message.mmd) · [PNG](../../docs/gallery/assets/message.png)

<details><summary>Reproduce</summary>

```bash
./scripts/run-container.sh mermaid --input examples/gallery/mermaid/message.mmd --mermaid-background white
```

</details>

## Charts

### Daily order volume

**Bars and line** · Compare the bars with the target line at 150 orders. Thursday and Friday exceed it.

![Daily order volume](../../docs/gallery/assets/traffic.png)

[Source](../../examples/gallery/mermaid/traffic.mmd) · [PNG](../../docs/gallery/assets/traffic.png)

<details><summary>Reproduce</summary>

```bash
./scripts/run-container.sh mermaid --input examples/gallery/mermaid/traffic.mmd --mermaid-background white
```

</details>

### Store conversion

**Sankey** · Follow 1,000 visits through the store. The widths show how 240 visits become purchases.

![Store conversion](../../docs/gallery/assets/visits.png)

[Source](../../examples/gallery/mermaid/visits.mmd) · [PNG](../../docs/gallery/assets/visits.png)

<details><summary>Reproduce</summary>

```bash
./scripts/run-container.sh mermaid --input examples/gallery/mermaid/visits.mmd --mermaid-background white
```

</details>

### Infrastructure spend

**Pie** · Break a sample $1,000 monthly budget into five categories. Compute accounts for 42%.

![Infrastructure spend](../../docs/gallery/assets/budget.png)

[Source](../../examples/gallery/mermaid/budget.mmd) · [PNG](../../docs/gallery/assets/budget.png)

<details><summary>Reproduce</summary>

```bash
./scripts/run-container.sh mermaid --input examples/gallery/mermaid/budget.mmd --mermaid-background white
```

</details>

### Service scorecard

**Radar** · Compare two sets of scores on a five-point scale. Higher scores are better on every axis.

![Service scorecard](../../docs/gallery/assets/scorecard.png)

[Source](../../examples/gallery/mermaid/scorecard.mmd) · [PNG](../../docs/gallery/assets/scorecard.png)

<details><summary>Reproduce</summary>

```bash
./scripts/run-container.sh mermaid --input examples/gallery/mermaid/scorecard.mmd --mermaid-background white
```

</details>

### Backlog priorities

**Quadrant** · Place work by relative impact and effort. Start with the high-impact items on the left.

![Backlog priorities](../../docs/gallery/assets/prioritization.png)

[Source](../../examples/gallery/mermaid/prioritization.mmd) · [PNG](../../docs/gallery/assets/prioritization.png)

<details><summary>Reproduce</summary>

```bash
./scripts/run-container.sh mermaid --input examples/gallery/mermaid/prioritization.mmd --mermaid-background white
```

</details>

## Planning

### Search rollout

**Gantt** · Schedule concurrent client and index work. Load testing waits for both tasks.

![Search rollout](../../docs/gallery/assets/release.png)

[Source](../../examples/gallery/mermaid/release.mmd) · [PNG](../../docs/gallery/assets/release.png)

<details><summary>Reproduce</summary>

```bash
./scripts/run-container.sh mermaid --input examples/gallery/mermaid/release.mmd --mermaid-background white
```

</details>

### Latency incident

**Timeline** · Walk through detection, mitigation and verification over 36 minutes.

![Latency incident](../../docs/gallery/assets/incident.png)

[Source](../../examples/gallery/mermaid/incident.mmd) · [PNG](../../docs/gallery/assets/incident.png)

<details><summary>Reproduce</summary>

```bash
./scripts/run-container.sh mermaid --input examples/gallery/mermaid/incident.mmd --mermaid-background white
```

</details>

### First project setup

**User journey** · Compare the developer and reviewer experience. Installation has the lowest rating.

![First project setup](../../docs/gallery/assets/onboarding.png)

[Source](../../examples/gallery/mermaid/onboarding.mmd) · [PNG](../../docs/gallery/assets/onboarding.png)

<details><summary>Reproduce</summary>

```bash
./scripts/run-container.sh mermaid --input examples/gallery/mermaid/onboarding.mmd --mermaid-background white
```

</details>

### Service review

**Mind map** · Organize review questions under availability, performance, operations and data.

![Service review](../../docs/gallery/assets/discovery.png)

[Source](../../examples/gallery/mermaid/discovery.mmd) · [PNG](../../docs/gallery/assets/discovery.png)

<details><summary>Reproduce</summary>

```bash
./scripts/run-container.sh mermaid --input examples/gallery/mermaid/discovery.mmd --mermaid-background white
```

</details>

### Documentation sprint

**Kanban** · Group seven tasks by status from ready through review to done.

![Documentation sprint](../../docs/gallery/assets/sprint.png)

[Source](../../examples/gallery/mermaid/sprint.mmd) · [PNG](../../docs/gallery/assets/sprint.png)

<details><summary>Reproduce</summary>

```bash
./scripts/run-container.sh mermaid --input examples/gallery/mermaid/sprint.mmd --mermaid-background white
```

</details>

## Project

### Six diagram workflows

**CLI architecture** · Match each input to the command, renderer and files it produces.

![Six diagram workflows](../../docs/diagrams/architecture.png)

[Source](../../docs/diagrams/architecture.yaml) · [SVG](../../docs/diagrams/architecture.svg) · [PNG](../../docs/diagrams/architecture.png) · [draw.io](../../docs/diagrams/architecture.drawio)

<details><summary>Reproduce</summary>

```bash
./scripts/run-container.sh spec --spec docs/diagrams/architecture.yaml --output architecture --format svg --format png --format drawio
```

</details>

### Python imports

**Module map** · Follow selected direct imports. Tests check these arrows against the source code.

![Python imports](../../docs/diagrams/modules.png)

[Source](../../docs/diagrams/modules.yaml) · [SVG](../../docs/diagrams/modules.svg) · [PNG](../../docs/diagrams/modules.png) · [draw.io](../../docs/diagrams/modules.drawio)

<details><summary>Reproduce</summary>

```bash
./scripts/run-container.sh spec --spec docs/diagrams/modules.yaml --output modules --format svg --format png --format drawio
```

</details>

### Inventory pipeline

**Icon layout** · See how four inputs merge into a shared graph, reports and optional exports.

![Inventory pipeline](../../docs/diagrams/graph-icons.png)

[Source](../../docs/diagrams/graph-icons.yaml) · [SVG](../../docs/diagrams/graph-icons.svg) · [PNG](../../docs/diagrams/graph-icons.png) · [draw.io](../../docs/diagrams/graph-icons.drawio)

<details><summary>Reproduce</summary>

```bash
./scripts/run-container.sh spec --spec docs/diagrams/graph-icons.yaml --output graph-icons --format svg --format png --format drawio
```

</details>

### Inventory without icons

**Text layout** · Compare the same inventory pipeline using colored boxes and multiline labels.

![Inventory without icons](../../docs/diagrams/graph.png)

[Source](../../docs/diagrams/graph.yaml) · [SVG](../../docs/diagrams/graph.svg) · [PNG](../../docs/diagrams/graph.png)

<details><summary>Reproduce</summary>

```bash
./scripts/run-container.sh spec --spec docs/diagrams/graph.yaml --output graph --format svg --format png --format drawio
```

</details>

### Partial collection

**TLA+ statechart** · Explore a bounded model of collection failures, reports and optional archives.

![Partial collection](../../docs/diagrams/Collection.svg)

[Source](../../docs/diagrams/Collection.tla) · [SVG](../../docs/diagrams/Collection.svg) · [Config](../../docs/diagrams/Collection.cfg) · [View](../../docs/diagrams/Collection.mjs) · [Mermaid](../../docs/diagrams/Collection.mmd)

<details><summary>Reproduce</summary>

```bash
uv run --frozen diagram-gen statechart --spec docs/diagrams/Collection.tla --config docs/diagrams/Collection.cfg --view docs/diagrams/Collection.mjs --out output/Collection --render svg
```

</details>

### Model checker verdicts

**TLA+ statechart** · See how the CLI handles checker outcomes and rendering errors in a bounded model.

![Model checker verdicts](../../docs/diagrams/Verdict.svg)

[Source](../../docs/diagrams/Verdict.tla) · [SVG](../../docs/diagrams/Verdict.svg) · [Config](../../docs/diagrams/Verdict.cfg) · [View](../../docs/diagrams/Verdict.mjs) · [Mermaid](../../docs/diagrams/Verdict.mmd)

<details><summary>Reproduce</summary>

```bash
uv run --frozen diagram-gen statechart --spec docs/diagrams/Verdict.tla --config docs/diagrams/Verdict.cfg --view docs/diagrams/Verdict.mjs --out output/Verdict --render svg
```

</details>
