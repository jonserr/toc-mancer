"""Kubernetes batch executor: render Job/ConfigMap/PVC manifests.

This never talks to a cluster. It emits standard manifests you can review and
``kubectl apply`` yourself, so the ``kubernetes`` executor is dry-run only.
"""

from __future__ import annotations

from typing import Any

import yaml

from tocmancer.batch.config import BatchConfig, BatchSite
from tocmancer.batch.local import site_docs_command

DEFAULT_IMAGE = "toc-mancer:latest"
DEFAULT_PVC = "tocmancer-output"
OUTPUT_MOUNT = "/data"


def _job_manifest(
    site: BatchSite,
    *,
    image: str,
    pvc: str,
    namespace: str,
    resources: dict[str, Any],
    backoff_limit: int,
) -> dict[str, Any]:
    command = site_docs_command(site, out=OUTPUT_MOUNT)
    return {
        "apiVersion": "batch/v1",
        "kind": "Job",
        "metadata": {
            "name": f"tocmancer-{site.name}",
            "namespace": namespace,
            "labels": {"app": "tocmancer", "site": site.name},
        },
        "spec": {
            "backoffLimit": backoff_limit,
            "template": {
                "metadata": {"labels": {"app": "tocmancer", "site": site.name}},
                "spec": {
                    "restartPolicy": "Never",
                    "containers": [
                        {
                            "name": "tocmancer",
                            "image": image,
                            "command": command,
                            "resources": resources,
                            "volumeMounts": [
                                {
                                    "name": "output",
                                    "mountPath": OUTPUT_MOUNT,
                                    "subPath": site.name,
                                }
                            ],
                        }
                    ],
                    "volumes": [{"name": "output", "persistentVolumeClaim": {"claimName": pvc}}],
                },
            },
        },
    }


def _pvc_manifest(pvc: str, *, namespace: str, storage: str) -> dict[str, Any]:
    return {
        "apiVersion": "v1",
        "kind": "PersistentVolumeClaim",
        "metadata": {"name": pvc, "namespace": namespace, "labels": {"app": "tocmancer"}},
        "spec": {
            "accessModes": ["ReadWriteOnce"],
            "resources": {"requests": {"storage": storage}},
        },
    }


def _configmap_manifest(config: BatchConfig, *, namespace: str) -> dict[str, Any]:
    listing = "\n".join(f"- {site.name}: {site.url} ({site.format})" for site in config.sites)
    return {
        "apiVersion": "v1",
        "kind": "ConfigMap",
        "metadata": {
            "name": "tocmancer-batch",
            "namespace": namespace,
            "labels": {"app": "tocmancer"},
        },
        "data": {"sites.txt": listing + "\n"},
    }


def build_kubernetes_manifests(
    config: BatchConfig,
    *,
    image: str = DEFAULT_IMAGE,
    pvc: str = DEFAULT_PVC,
    namespace: str = "default",
    storage: str = "1Gi",
    backoff_limit: int = 2,
    cpu_request: str = "250m",
    cpu_limit: str = "1",
    memory_request: str = "256Mi",
    memory_limit: str = "1Gi",
) -> list[dict[str, Any]]:
    resources = {
        "requests": {"cpu": cpu_request, "memory": memory_request},
        "limits": {"cpu": cpu_limit, "memory": memory_limit},
    }
    manifests: list[dict[str, Any]] = [
        _pvc_manifest(pvc, namespace=namespace, storage=storage),
        _configmap_manifest(config, namespace=namespace),
    ]
    manifests.extend(
        _job_manifest(
            site,
            image=image,
            pvc=pvc,
            namespace=namespace,
            resources=resources,
            backoff_limit=backoff_limit,
        )
        for site in config.sites
    )
    return manifests


def render_kubernetes_yaml(config: BatchConfig, **kwargs: Any) -> str:
    manifests = build_kubernetes_manifests(config, **kwargs)
    return yaml.safe_dump_all(manifests, sort_keys=False, default_flow_style=False)
