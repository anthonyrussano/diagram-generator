from __future__ import annotations

import importlib
import inspect
import pkgutil
import re
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path


ASSET_ICON_PREFIX = "asset:"
ICON_ASSET_DIR = Path(__file__).parent / "assets" / "icons"

# Discovery order only; it has no effect on alias resolution. A short class
# name (e.g. "Firewall") that exists under more than one provider is never
# given a short-name alias at all (see _builtin_short_name_aliases) rather than being
# resolved via provider precedence, since guessing the wrong provider's icon
# would be more misleading than falling back to canonical
# provider.category.icon names, which are always unambiguous.
DIAGRAM_PROVIDER_ORDER = (
    "programming",
    "saas",
    "onprem",
    "k8s",
    "aws",
    "azure",
    "gcp",
    "alibabacloud",
    "digitalocean",
    "elastic",
    "firebase",
    "ibm",
    "oci",
    "openstack",
    "outscale",
    "generic",
    "gis",
    "c4",
)


# Project-authored pictograms, deliberately available only by qualified name.
WORKFLOW_ICONS = {
    "GraphData": "graph-data",
    "Collectors": "collectors",
    "BlindSpots": "blind-spots",
    "ReviewBundle": "review-bundle",
    "Mermaid": "mermaid",
    "Graphviz": "graphviz",
    "Drawio": "drawio",
    "Ferroprint": "ferroprint",
    "TLC": "tlc",
    "Json": "json",
    "Statechart": "statechart",
}

# Stable aliases used by collectors, specs, and common human-written graph kinds.
# The dynamic catalog below additionally exposes every public icon shipped by the
# installed diagrams package as provider.category.icon.
ICON_ALIASES: dict[str, str] = {
    "aws.alb": "diagrams.aws.network.ALB",
    "aws.elb": "diagrams.aws.network.ELB",
    "aws.vpc": "diagrams.aws.network.VPC",
    **{f"custom.workflow.{name}": f"asset:{stem}.png" for name, stem in WORKFLOW_ICONS.items()},
    "aws.subnet": "diagrams.generic.network.Subnet",
    "aws.subnet.private": "diagrams.aws.network.PrivateSubnet",
    "aws.subnet.public": "diagrams.aws.network.PublicSubnet",
    "aws.tgw": "diagrams.aws.network.TransitGateway",
    "aws.directconnect": "diagrams.aws.network.DirectConnect",
    "aws.nacl": "diagrams.aws.network.Nacl",
    "aws.nat": "diagrams.aws.network.NATGateway",
    "aws.igw": "diagrams.aws.network.InternetGateway",
    "aws.route53": "diagrams.aws.network.Route53",
    "aws.cloudfront": "diagrams.aws.network.CloudFront",
    "aws.endpoint": "diagrams.aws.network.Endpoint",
    "aws.ec2": "diagrams.aws.compute.EC2",
    "aws.lambda": "diagrams.aws.compute.Lambda",
    "aws.ecs": "diagrams.aws.compute.ECS",
    "aws.eks": "diagrams.aws.compute.EKS",
    "aws.rds": "diagrams.aws.database.RDS",
    "aws.dynamodb": "diagrams.aws.database.Dynamodb",
    "aws.elasticache": "diagrams.aws.database.Elasticache",
    "aws.redshift": "diagrams.aws.database.Redshift",
    "aws.s3": "diagrams.aws.storage.S3",
    "aws.efs": "diagrams.aws.storage.EFS",
    "aws.ebs": "diagrams.aws.storage.EBS",
    "aws.sqs": "diagrams.aws.integration.SQS",
    "aws.sns": "diagrams.aws.integration.SNS",
    "aws.kinesis": "diagrams.aws.analytics.Kinesis",
    "aws.shield": "diagrams.aws.security.Shield",
    "aws.waf": "diagrams.aws.security.WAF",
    "aws.acm": "diagrams.aws.security.CertificateManager",
    "aws.iam": "diagrams.aws.security.IAM",
    "aws.iam.role": "diagrams.aws.security.IAMRole",
    "aws.secretsmanager": "diagrams.aws.security.SecretsManager",
    "aws.ssm": "diagrams.aws.management.SystemsManagerParameterStore",
    "aws.cloudwatch": "diagrams.aws.management.Cloudwatch",
    "aws.sg": "diagrams.generic.network.Firewall",
    "tf.aws_security_group": "diagrams.generic.network.Firewall",
    "tf.aws_iam_role": "diagrams.aws.security.IAMRole",
    "tf.aws_iam_policy": "diagrams.aws.security.IAMPermissions",
    "tf.aws_instance": "diagrams.aws.compute.EC2",
    "tf.aws_ami": "diagrams.aws.compute.EC2Ami",
    "tf.aws_vpc": "diagrams.aws.network.VPC",
    # A subnet declaration does not establish public/private routing.
    "tf.aws_subnet": "diagrams.generic.network.Subnet",
    "k8s.deploy": "diagrams.k8s.compute.Deployment",
    "k8s.deployment": "diagrams.k8s.compute.Deployment",
    "k8s.pod": "diagrams.k8s.compute.Pod",
    "k8s.job": "diagrams.k8s.compute.Job",
    "k8s.cronjob": "diagrams.k8s.compute.Cronjob",
    "k8s.secret": "diagrams.k8s.podconfig.Secret",
    "k8s.configmap": "diagrams.k8s.podconfig.ConfigMap",
    "k8s.pv": "diagrams.k8s.storage.PersistentVolume",
    "k8s.pvc": "diagrams.k8s.storage.PersistentVolumeClaim",
    "k8s.ingress": "diagrams.k8s.network.Ingress",
    "k8s.svc": "diagrams.k8s.network.Service",
    "k8s.service": "diagrams.k8s.network.Service",
    "k8s.sa": "diagrams.k8s.rbac.ServiceAccount",
    "k8s.helm": "diagrams.k8s.ecosystem.Helm",
    "k8s.extdns": "diagrams.k8s.ecosystem.ExternalDns",
    "k8s.crd": "diagrams.k8s.others.CRD",
    "azure.activedirectory": "diagrams.azure.identity.ActiveDirectory",
    "azure.entra": "diagrams.azure.identity.ActiveDirectory",
    "local.host": "diagrams.onprem.compute.Server",
    "local.network_interface": f"{ASSET_ICON_PREFIX}network-interface.png",
    "local.network_interface.ethernet": f"{ASSET_ICON_PREFIX}network-interface.png",
    "local.network_interface.loopback": f"{ASSET_ICON_PREFIX}network-interface.png",
    "local.ip_address.ipv4": "diagrams.generic.network.Subnet",
    "local.ip_address.ipv6": "diagrams.generic.network.Subnet",
    "local.gateway": "diagrams.generic.network.Router",
    "network": "diagrams.onprem.network.Internet",
    "internet": "diagrams.onprem.network.Internet",
    "user": "diagrams.onprem.client.User",
    "users": "diagrams.onprem.client.Users",
    "generic.firewall": "diagrams.generic.network.Firewall",
    "generic.rack": "diagrams.generic.compute.Rack",
    "generic.blank": "diagrams.generic.blank.Blank",
    "onprem.user": "diagrams.onprem.client.User",
    "onprem.client": "diagrams.onprem.client.Client",
    "onprem.users": "diagrams.onprem.client.Users",
    "onprem.prometheus": "diagrams.onprem.monitoring.Prometheus",
    "onprem.grafana": "diagrams.onprem.monitoring.Grafana",
    "onprem.vault": "diagrams.onprem.security.Vault",
    "onprem.githubactions": "diagrams.onprem.ci.GithubActions",
    "onprem.terraform": "diagrams.onprem.iac.Terraform",
    "onprem.github": "diagrams.onprem.vcs.Github",
    "cloudflare": "diagrams.saas.cdn.Cloudflare",
    "cloudflare.cdn": "diagrams.saas.cdn.Cloudflare",
    "cloudflare.dns": "diagrams.saas.cdn.Cloudflare",
    "supabase": f"{ASSET_ICON_PREFIX}supabase.png",
    "supabase.auth": f"{ASSET_ICON_PREFIX}supabase.png",
    "supabase.database": f"{ASSET_ICON_PREFIX}supabase.png",
    "supabase.edge": f"{ASSET_ICON_PREFIX}supabase.png",
    "supabase.functions": f"{ASSET_ICON_PREFIX}supabase.png",
    "supabase.storage": f"{ASSET_ICON_PREFIX}supabase.png",
    "custom.supabase.supabase": f"{ASSET_ICON_PREFIX}supabase.png",
    "custom.local.networkinterface": f"{ASSET_ICON_PREFIX}network-interface.png",
    "github.actions": "diagrams.onprem.ci.GithubActions",
    "githubactions": "diagrams.onprem.ci.GithubActions",
    "gitlab.ci": "diagrams.onprem.ci.GitlabCI",
    "gitlabci": "diagrams.onprem.ci.GitlabCI",
    "googlecloud": "diagrams.gcp.compute.ComputeEngine",
    "gcp": "diagrams.gcp.compute.ComputeEngine",
    "postgres": "diagrams.onprem.database.PostgreSQL",
    "postgresql": "diagrams.onprem.database.PostgreSQL",
    "mongo": "diagrams.onprem.database.MongoDB",
    "mongodb": "diagrams.onprem.database.MongoDB",
    "docker": "diagrams.onprem.container.Docker",
    "kubernetes": "diagrams.k8s.compute.Pod",
    "k8s": "diagrams.k8s.compute.Pod",
    "node": "diagrams.programming.language.NodeJS",
    "nodejs": "diagrams.programming.language.NodeJS",
    "js": "diagrams.programming.language.JavaScript",
    "javascript": "diagrams.programming.language.JavaScript",
    "ts": "diagrams.programming.language.TypeScript",
    "typescript": "diagrams.programming.language.TypeScript",
    "golang": "diagrams.programming.language.Go",
    "c++": "diagrams.programming.language.Cpp",
    "c#": "diagrams.programming.language.Csharp",
    ".net": "diagrams.programming.framework.DotNet",
    "dotnet": "diagrams.programming.framework.DotNet",
    "next": "diagrams.programming.framework.NextJs",
    "next.js": "diagrams.programming.framework.NextJs",
    "nextjs": "diagrams.programming.framework.NextJs",
    "fastapi": "diagrams.programming.framework.FastAPI",
    "graphql": "diagrams.programming.framework.GraphQL",
    "github": "diagrams.onprem.vcs.Github",
    "gitlab": "diagrams.onprem.vcs.Gitlab",
    "terraform": "diagrams.onprem.iac.Terraform",
    "argocd": "diagrams.onprem.gitops.ArgoCD",
    "prometheus": "diagrams.onprem.monitoring.Prometheus",
    "grafana": "diagrams.onprem.monitoring.Grafana",
    "datadog": "diagrams.saas.logging.Datadog",
    "newrelic": "diagrams.saas.logging.NewRelic",
    "elasticsearch": "diagrams.elastic.elasticsearch.Elasticsearch",
    "logstash": "diagrams.elastic.elasticsearch.Logstash",
    "kibana": "diagrams.elastic.elasticsearch.Kibana",
    "deployment": "diagrams.k8s.compute.Deployment",
    "pod": "diagrams.k8s.compute.Pod",
    "service": "diagrams.k8s.network.Service",
    "ingress": "diagrams.k8s.network.Ingress",
    "secret": "diagrams.k8s.podconfig.Secret",
    "configmap": "diagrams.k8s.podconfig.ConfigMap",
    "namespace": "diagrams.k8s.compute.Deployment",
    "serviceaccount": "diagrams.k8s.rbac.ServiceAccount",
    "loadbalancer": "diagrams.aws.network.ALB",
    "database": "diagrams.programming.flowchart.Database",
    "storage": "diagrams.programming.flowchart.StoredData",
    "file": "diagrams.programming.flowchart.Document",
    "document": "diagrams.programming.flowchart.Document",
    "dns": "diagrams.onprem.dns.Coredns",
    "certificate": "diagrams.onprem.certificates.CertManager",
    "monitoring": "diagrams.onprem.monitoring.Prometheus",
    "security": "diagrams.generic.network.Firewall",
    "auth": "diagrams.saas.identity.Auth0",
    "iam": "diagrams.aws.security.IAM",
    "actor": "diagrams.onprem.client.User",
}


# Bare English/infra category words. Each is a legitimate exact `kind`/`label`
# value (a JSON node with kind: "user" should still render a person icon, and
# kind: "service" should still render a Service icon), but none of them
# reliably identify a technology when found as one word inside a longer,
# human-written label or a structured `provider_resource_type` kind string.
# "user-service"/"users-service" would otherwise match "user(s)" and render a
# backend service as a person icon; "auth-service" would get branded with the
# Auth0 logo though it may not use Auth0; "customer-service" or
# "deployment-pipeline" would get an arbitrary Kubernetes Service/Deployment
# icon despite naming a concept the catalog has no real evidence for. Unlike
# distinctive technology/brand names (cloudflare, docker, postgres, ...),
# which map a name to that exact same technology's icon, these bare words map
# a broad category or platform name to one arbitrarily chosen representative
# sub-icon (e.g. "gcp"/"kubernetes" -> a Compute Engine instance / a Pod, out
# of hundreds of unrelated resource types each platform actually has), so they
# only resolve on a full-string match; they are skipped by the per-token
# fallback below. A structured `tf.gcp_storage_bucket` or `tf.k8s_secret` kind
# must not silently render as a generic compute instance or Pod just because
# the token "gcp"/"k8s" appears in it. Precise cases that would otherwise be
# lost this way (e.g. a Terraform `aws_security_group`/`aws_iam_role`) get
# their own explicit full-string alias instead of relying on a bare word.
# "node" gets the same treatment for a different reason: in this project's
# own domain vocabulary, "node" is the generic term for a graph entity, so
# "node-1"/"node-service"/"api-node" would otherwise be branded as Node.js
# purely because that word is a substring of practically every node id.
GENERIC_KIND_ONLY_ALIASES = frozenset(
    {
        "network",
        "internet",
        "user",
        "users",
        "actor",
        "auth",
        "iam",
        "gcp",
        "googlecloud",
        "kubernetes",
        "k8s",
        "node",
        "deployment",
        "pod",
        "service",
        "ingress",
        "secret",
        "configmap",
        "namespace",
        "serviceaccount",
        "loadbalancer",
        "database",
        "storage",
        "file",
        "document",
        "dns",
        "certificate",
        "monitoring",
        "security",
    }
)


FILE_EXTENSION_ICONS = {
    ".bash": "diagrams.programming.language.Bash",
    ".c": "diagrams.programming.language.C",
    ".cc": "diagrams.programming.language.Cpp",
    ".cpp": "diagrams.programming.language.Cpp",
    ".cs": "diagrams.programming.language.Csharp",
    ".dart": "diagrams.programming.language.Dart",
    ".ex": "diagrams.programming.language.Elixir",
    ".exs": "diagrams.programming.language.Elixir",
    ".go": "diagrams.programming.language.Go",
    ".java": "diagrams.programming.language.Java",
    ".js": "diagrams.programming.language.JavaScript",
    ".jsx": "diagrams.programming.framework.React",
    ".kt": "diagrams.programming.language.Kotlin",
    ".kts": "diagrams.programming.language.Kotlin",
    ".php": "diagrams.programming.language.PHP",
    ".py": "diagrams.programming.language.Python",
    ".r": "diagrams.programming.language.R",
    ".rb": "diagrams.programming.language.Ruby",
    ".rs": "diagrams.programming.language.Rust",
    ".scala": "diagrams.programming.language.Scala",
    ".sh": "diagrams.programming.language.Bash",
    ".sql": "diagrams.programming.language.Sql",
    ".swift": "diagrams.programming.language.Swift",
    ".ts": "diagrams.programming.language.TypeScript",
    ".tsx": "diagrams.programming.framework.React",
    ".vue": "diagrams.programming.framework.Vue",
}


@dataclass(frozen=True, slots=True)
class IconInfo:
    name: str
    path: str
    provider: str
    category: str


def normalize_icon_key(value: str) -> str:
    value = value.casefold().replace("+", "plus").replace("#", "sharp")
    segments = re.split(r"[.:/\\]+", value.strip())
    normalized = [re.sub(r"[^a-z0-9]+", "", segment) for segment in segments]
    return ".".join(segment for segment in normalized if segment)


@lru_cache(maxsize=1)
def discover_builtin_icons() -> tuple[IconInfo, ...]:
    icons: list[IconInfo] = []
    for provider in DIAGRAM_PROVIDER_ORDER:
        package_name = f"diagrams.{provider}"
        try:
            package = importlib.import_module(package_name)
        except (ImportError, AttributeError):
            continue

        package_path = getattr(package, "__path__", None)
        if package_path is None:
            continue

        modules = sorted(pkgutil.walk_packages(package_path, f"{package_name}."), key=lambda item: item.name)
        for module_info in modules:
            try:
                module = importlib.import_module(module_info.name)
            except (ImportError, AttributeError):
                continue

            category = module_info.name.removeprefix(f"{package_name}.")
            for class_name, icon_class in sorted(vars(module).items()):
                if class_name.startswith("_"):
                    continue
                if not inspect.isclass(icon_class) or icon_class.__module__ != module.__name__:
                    continue
                name = f"{provider}.{category}.{class_name}"
                icons.append(
                    IconInfo(
                        name=name,
                        path=f"{module.__name__}.{class_name}",
                        provider=provider,
                        category=category,
                    )
                )

    return tuple(sorted(icons, key=lambda icon: (icon.name.casefold(), icon.name)))


@lru_cache(maxsize=1)
def _normalized_explicit_aliases() -> dict[str, str]:
    return {normalize_icon_key(alias): path for alias, path in ICON_ALIASES.items()}


@lru_cache(maxsize=1)
def _builtin_qualified_aliases() -> dict[str, str]:
    """Provider-qualified builtin names: provider.category.Class, its
    diagrams.-prefixed form, and provider.Class. Every key here names its
    provider explicitly, so it is safe to resolve even when the caller only
    intended a generic label/kind rather than an explicit icon choice.
    """
    aliases: dict[str, str] = {}
    provider_names: dict[str, list[IconInfo]] = {}

    for icon in discover_builtin_icons():
        canonical_key = normalize_icon_key(icon.name)
        aliases.setdefault(canonical_key, icon.path)
        aliases.setdefault(normalize_icon_key(f"diagrams.{icon.name}"), icon.path)

        class_name = icon.name.rsplit(".", 1)[-1]
        provider_names.setdefault(normalize_icon_key(f"{icon.provider}.{class_name}"), []).append(icon)

    for key, matches in provider_names.items():
        unique_paths = sorted({match.path for match in matches})
        if len(unique_paths) == 1:
            aliases.setdefault(key, unique_paths[0])

    return aliases


@lru_cache(maxsize=1)
def _builtin_short_name_aliases() -> dict[str, str]:
    """Bare class names (e.g. "role", "policy", "node") with no provider
    qualifier. Whether one of these is unambiguous is an accident of what the
    installed `diagrams` package happens to ship (a class named "Role" only
    existing under k8s.rbac today doesn't mean "role" means Kubernetes RBAC),
    so these are only safe when a caller explicitly names an icon, never for
    inferring an icon from an ordinary kind/label/node id.
    """
    short_names: dict[str, list[IconInfo]] = {}
    for icon in discover_builtin_icons():
        class_name = icon.name.rsplit(".", 1)[-1]
        short_names.setdefault(normalize_icon_key(class_name), []).append(icon)

    aliases: dict[str, str] = {}
    for key, matches in short_names.items():
        unique_paths = sorted({match.path for match in matches})
        if len(unique_paths) == 1:
            aliases[key] = unique_paths[0]
    return aliases


def _lookup_named_icon(value: str, *, allow_ambiguous_short_names: bool) -> str | None:
    raw = value.strip()
    if not raw:
        return None
    if raw.startswith(ASSET_ICON_PREFIX) and resolve_asset_path(raw) is not None:
        return raw

    key = normalize_icon_key(raw)
    explicit = _normalized_explicit_aliases()
    if key in explicit:
        return explicit[key]

    qualified = _builtin_qualified_aliases()
    if key in qualified:
        return qualified[key]

    # `allow_ambiguous_short_names` is only true for an explicitly chosen
    # icon (attrs.icon, or a bare name passed to resolve_spec_icon). Inferring
    # an icon from an ordinary kind/label/node id must not consult bare,
    # unqualified short names at all: see _builtin_short_name_aliases.
    if allow_ambiguous_short_names:
        short_names = _builtin_short_name_aliases()
        return short_names.get(key)

    # Per-token fallback only draws from the small, hand-reviewed `explicit`
    # aliases, never the dynamically discovered builtin catalog at all (even
    # its provider-qualified names): a structured `provider_resource_type`
    # kind (like "tf.aws_iam_role") must not pick up an unrelated provider's
    # icon just because one of its underscore-separated words happens to
    # match some other provider's class name.
    tokens = [normalize_icon_key(token) for token in re.split(r"[^a-zA-Z0-9+#]+", raw) if token]
    for token in tokens:
        if token in GENERIC_KIND_ONLY_ALIASES:
            continue
        if token in explicit:
            return explicit[token]
    return None


def resolve_node_icon(
    kind: str,
    label: str,
    node_id: str,
    *,
    explicit_icon: str | None = None,
) -> str | None:
    if explicit_icon:
        return _lookup_named_icon(explicit_icon, allow_ambiguous_short_names=True)

    suffix = Path(label.strip()).suffix.casefold()
    if suffix in FILE_EXTENSION_ICONS:
        return FILE_EXTENSION_ICONS[suffix]

    for candidate in (kind, label, node_id):
        resolved = _lookup_named_icon(candidate, allow_ambiguous_short_names=False)
        if resolved:
            return resolved
    return None


def resolve_spec_icon(icon: str | None) -> str | None:
    if not icon:
        return None
    return _lookup_named_icon(icon, allow_ambiguous_short_names=True)


def resolve_asset_path(icon_ref: str) -> Path | None:
    if not icon_ref.startswith(ASSET_ICON_PREFIX):
        return None
    relative_path = icon_ref.removeprefix(ASSET_ICON_PREFIX)
    path = (ICON_ASSET_DIR / relative_path).resolve()
    if path.parent != ICON_ASSET_DIR.resolve() or not path.is_file():
        return None
    return path


def list_icon_catalog(*, search: str | None = None, provider: str | None = None) -> list[IconInfo]:
    icons = list(discover_builtin_icons())
    if not icons:
        raise RuntimeError(
            "Listing icons requires the 'diagrams' package. "
            "Install the render extra first: uv sync --extra render"
        )
    icons.append(
        IconInfo(
            name="custom.supabase.Supabase",
            path=f"{ASSET_ICON_PREFIX}supabase.png",
            provider="custom",
            category="supabase",
        )
    )
    icons.append(
        IconInfo(
            name="custom.local.NetworkInterface",
            path=f"{ASSET_ICON_PREFIX}network-interface.png",
            provider="custom",
            category="local",
        )
    )

    icons.extend(
        IconInfo(f"custom.workflow.{name}", f"asset:{stem}.png", "custom", "workflow")
        for name, stem in WORKFLOW_ICONS.items()
    )
    if provider:
        provider_key = provider.casefold()
        icons = [icon for icon in icons if icon.provider.casefold() == provider_key]
    if search:
        search_key = normalize_icon_key(search)
        icons = [icon for icon in icons if search_key in normalize_icon_key(icon.name)]
    return sorted(icons, key=lambda icon: (icon.name.casefold(), icon.name))
