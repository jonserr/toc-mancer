"""Batch documentation compilation: local and Kubernetes (dry-run) executors."""

from tocmancer.batch.config import (
    BatchConfig,
    BatchSite,
    load_batch_config,
    parse_batch_config,
)
from tocmancer.batch.kubernetes import build_kubernetes_manifests, render_kubernetes_yaml
from tocmancer.batch.local import plan_local_jobs, site_docs_command

__all__ = [
    "BatchConfig",
    "BatchSite",
    "build_kubernetes_manifests",
    "load_batch_config",
    "parse_batch_config",
    "plan_local_jobs",
    "render_kubernetes_yaml",
    "site_docs_command",
]
