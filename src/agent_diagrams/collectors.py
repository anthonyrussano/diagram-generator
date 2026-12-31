from __future__ import annotations

import json
import os
import subprocess
from pathlib import Path
from typing import Any

import yaml

from .model import Edge, GraphData, Node
from .terraform import collect_terraform
from .kubernetes import collect_kubernetes_objects


def _run_json(cmd: list[str]) -> Any:
    out = subprocess.run(cmd, check=True, capture_output=True, text=True)
    return json.loads(out.stdout or "{}")


def _run_text(cmd: list[str]) -> str:
    out = subprocess.run(cmd, check=True, capture_output=True, text=True)
    return out.stdout or ""


def _safe_name(value: str | None, fallback: str) -> str:
    if not value:
        return fallback
    return str(value)


def collect_from_aws_cli(profile: str, region: str) -> GraphData:
    graph = GraphData(metadata={"source": "aws", "profile": profile, "region": region})
    base = ["aws", "--profile", profile, "--region", region]

    failures = []
    succeeded = False

    def query(service: str, operation: str) -> dict:
        nonlocal succeeded
        try:
            result = _run_json(base + [service, operation])
            succeeded = True
            return result
        except (subprocess.CalledProcessError, json.JSONDecodeError) as exc:
            failures.append(f"aws {service} {operation}: {exc}")
            return {}

    vpcs = query("ec2", "describe-vpcs")
    subnets = query("ec2", "describe-subnets")
    instances = query("ec2", "describe-instances")
    lambdas = query("lambda", "list-functions")
    rds = query("rds", "describe-db-instances")
    albs = query("elbv2", "describe-load-balancers")
    s3 = query("s3api", "list-buckets")
    ddb = query("dynamodb", "list-tables")
    eks = query("eks", "list-clusters")
    ecs = query("ecs", "list-clusters")

    if failures:
        graph.metadata["warnings"] = failures
        if not succeeded:
            raise RuntimeError("All AWS queries failed: " + "; ".join(failures))

    for v in vpcs.get("Vpcs", []):
        vid = v.get("VpcId", "unknown-vpc")
        graph.add_node(Node(id=f"aws:vpc:{vid}", label=vid, kind="aws.vpc", source="aws", attrs=v))

    for s in subnets.get("Subnets", []):
        sid = s.get("SubnetId", "unknown-subnet")
        vpc_id = s.get("VpcId")
        n = Node(id=f"aws:subnet:{sid}", label=sid, kind="aws.subnet", source="aws", attrs=s)
        graph.add_node(n)
        if vpc_id:
            graph.add_edge(Edge(src=n.id, dst=f"aws:vpc:{vpc_id}", rel="in", source="aws"))

    for r in instances.get("Reservations", []):
        for i in r.get("Instances", []):
            iid = i.get("InstanceId", "unknown-instance")
            sid = i.get("SubnetId")
            node = Node(id=f"aws:ec2:{iid}", label=iid, kind="aws.ec2", source="aws", attrs=i)
            graph.add_node(node)
            if sid:
                graph.add_edge(Edge(src=node.id, dst=f"aws:subnet:{sid}", rel="in", source="aws"))

    for fn in lambdas.get("Functions", []):
        arn = fn.get("FunctionArn", "unknown-lambda")
        node = Node(id=f"aws:lambda:{arn}", label=_safe_name(fn.get("FunctionName"), arn), kind="aws.lambda", source="aws", attrs=fn)
        graph.add_node(node)
        vpc_cfg = fn.get("VpcConfig", {})
        for sid in vpc_cfg.get("SubnetIds") or []:
            graph.add_edge(Edge(src=node.id, dst=f"aws:subnet:{sid}", rel="runs_in", source="aws"))

    for db in rds.get("DBInstances", []):
        dbid = db.get("DBInstanceIdentifier", "unknown-rds")
        node = Node(id=f"aws:rds:{dbid}", label=dbid, kind="aws.rds", source="aws", attrs=db)
        graph.add_node(node)
        for sn in db.get("DBSubnetGroup", {}).get("Subnets", []):
            sid = sn.get("SubnetIdentifier")
            if sid:
                graph.add_edge(Edge(src=node.id, dst=f"aws:subnet:{sid}", rel="in", source="aws"))

    for lb in albs.get("LoadBalancers", []):
        arn = lb.get("LoadBalancerArn", "unknown-alb")
        node = Node(id=f"aws:alb:{arn}", label=_safe_name(lb.get("LoadBalancerName"), arn), kind="aws.alb", source="aws", attrs=lb)
        graph.add_node(node)
        for az in lb.get("AvailabilityZones", []):
            sid = az.get("SubnetId")
            if sid:
                graph.add_edge(Edge(src=node.id, dst=f"aws:subnet:{sid}", rel="attached_to", source="aws"))

    for b in s3.get("Buckets", []):
        name = b.get("Name", "unknown-bucket")
        graph.add_node(Node(id=f"aws:s3:{name}", label=name, kind="aws.s3", source="aws", attrs=b))

    for t in ddb.get("TableNames", []):
        graph.add_node(Node(id=f"aws:dynamodb:{t}", label=t, kind="aws.dynamodb", source="aws"))

    for c in eks.get("clusters", []):
        graph.add_node(Node(id=f"aws:eks:{c}", label=c, kind="aws.eks", source="aws"))

    for arn in ecs.get("clusterArns", []):
        graph.add_node(Node(id=f"aws:ecs:{arn}", label=arn.split("/")[-1], kind="aws.ecs", source="aws"))

    return graph


def _metadata_paths(paths: list[Path]) -> list[str]:
    cwd = Path.cwd().resolve()
    values: list[str] = []
    for path in paths:
        resolved = path.resolve()
        try:
            values.append(resolved.relative_to(cwd).as_posix())
        except ValueError:
            values.append(str(resolved))
    return values


def collect_from_json(paths: list[Path]) -> GraphData:
    graph = GraphData(metadata={"source": "json", "inputs": _metadata_paths(paths)})
    for path in paths:
        data = json.loads(path.read_text())
        if isinstance(data, dict) and "nodes" in data:
            for n in data.get("nodes", []):
                if not isinstance(n.get("description", ""), str):
                    raise ValueError(f"{path.name}: node {n.get('id')} description must be text")
                graph.add_node(
                    Node(
                        id=str(n["id"]),
                        label=str(n.get("label", n["id"])),
                        kind=str(n.get("kind", "json.node")),
                        source="json",
                        attrs=n.get("attrs", {}),
                        description=n.get("description", ""),
                    )
                )
            for e in data.get("edges", []):
                graph.add_edge(
                    Edge(
                        src=str(e["src"]),
                        dst=str(e["dst"]),
                        rel=str(e.get("rel", "related_to")),
                        source="json",
                        attrs=e.get("attrs", {}),
                    )
                )
            continue

        root_id = f"json:file:{path.name}"
        graph.add_node(Node(id=root_id, label=path.name, kind="json.file", source="json", attrs={"path": str(path)}))
    return graph


def collect_from_terraform(paths: list[Path]) -> GraphData:
    return collect_terraform(paths, _metadata_paths(paths))


def collect_from_helm_charts(
    chart_paths: list[Path],
    values_files: list[Path],
    namespace: str,
    release_prefix: str,
) -> list[dict[str, Any]]:
    docs: list[dict[str, Any]] = []
    for idx, chart in enumerate(chart_paths, start=1):
        release_name = f"{release_prefix}-{idx}"
        cmd = ["helm", "template", release_name, str(chart), "--namespace", namespace]
        for values_file in values_files:
            cmd.extend(["--values", str(values_file)])

        rendered = _run_text(cmd)
        for d in yaml.safe_load_all(rendered):
            if isinstance(d, dict):
                docs.append(d)
    return docs


def collect_from_kubernetes(
    manifest_paths: list[Path],
    use_live_cluster: bool,
    extra_docs: list[dict[str, Any]] | None = None,
) -> GraphData:
    metadata = {
        "source": "kubernetes",
        "inputs": _metadata_paths(manifest_paths),
        "live": use_live_cluster,
    }

    docs: list[dict[str, Any]] = []
    warnings: list[str] = []
    for path in sorted(manifest_paths):
        try:
            with path.open("r") as fh:
                for d in yaml.safe_load_all(fh):
                    if isinstance(d, dict):
                        docs.append(d)
        except (OSError, yaml.YAMLError) as exc:
            warnings.append(f"{path.name}: unable to parse Kubernetes YAML: {exc}")

    if extra_docs:
        docs.extend(extra_docs)

    if use_live_cluster:
        try:
            live = _run_json(["kubectl", "get", "all", "--all-namespaces", "-o", "json"])
            docs.extend(live.get("items", []))
        except (OSError, subprocess.CalledProcessError, json.JSONDecodeError) as exc:
            if not docs:
                raise
            warnings.append(f"Live kubectl collection failed: {exc}")

    graph = collect_kubernetes_objects(docs, metadata)
    graph.metadata["warnings"] = sorted(set(graph.metadata["warnings"] + warnings))
    return graph


def discover_files(root: Path, *, output_dir: Path | None = None) -> dict[str, list[Path]]:
    """Classify each file once. Never rediscover a nested run directory."""
    result = {"tf": [], "json": [], "tfstate": [], "tfjson": [], "k8s": []}
    exclude = {".terraform", ".git", ".venv", "node_modules", "__pycache__"}
    output = output_dir.resolve() if output_dir else None
    for directory, dirs, files in os.walk(root):
        parent = Path(directory)
        dirs[:] = [
            name for name in dirs
            if name not in exclude and (output is None or (parent / name).resolve() != output)
        ]
        for name in files:
            path = parent / name
            if not path.is_file():
                continue
            if name.endswith(".tf.json"):
                result["tfjson"].append(path)
            elif path.suffix in {".tf", ".json", ".tfstate"}:
                result[path.suffix[1:]].append(path)
            elif path.suffix in {".yaml", ".yml"} and any(
                token in str(path).lower() for token in ("k8s", "kube", "manif", "chart")
            ):
                result["k8s"].append(path)
    return {kind: sorted(paths) for kind, paths in result.items()}
