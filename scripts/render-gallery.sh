#!/usr/bin/env bash
# Run ./scripts/build-container.sh first. Render only the repository's trusted examples.
set -euo pipefail
cd "$(dirname "$0")/.."
mkdir -p output
stage=$(mktemp -d output/gallery.XXXXXXXX)
echo "Staging in $stage"
src=examples/gallery
dest=docs/gallery/assets
run=./scripts/run-container.sh
formats=(--format svg --format png --format drawio)
"$run" spec-batch --spec-dir "$src/specs" --out-dir "$stage" "${formats[@]}"
"$run" compare --spec "$src/migration.yaml" --output-prefix migration --out-dir "$stage" "${formats[@]}"
"$run" python --script examples/python-architecture.py --output workers --out-dir "$stage" "${formats[@]}"
collect() {
    local name=$1
    shift
    "$run" --name "$name" --out-dir "$stage" --review-bundle "$@"
    for ext in svg png drawio; do
        cp "$stage/$name/$name.diagram.$ext" "$stage/$name.$ext"
    done
    cp "$stage/$name/$name".{graph.json,ferroprint.json,mmd} "$stage/"
}
collect terraform --source terraform --terraform examples/terraform-hcl --diagram-icon-layout left
collect kubernetes --source kubernetes --k8s examples/k8s-relationships.yaml
collect backup --source json --json "$src/backup.json"
for file in "$src"/mermaid/*.mmd; do
    "$run" mermaid --input "$file" --out-dir "$stage" --format png --mermaid-background white
done

mkdir -p "$dest"
cp "$stage"/*.{png,svg,drawio,json} "$stage/migration_diff.md" "$dest/"
cp "$stage"/{backup,kubernetes,terraform}.mmd "$dest/"
python3 scripts/gallery.py
