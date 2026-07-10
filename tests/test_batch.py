"""Batch executor: config parsing, local planning, Kubernetes YAML generation."""

from pathlib import Path

import pytest
import yaml
from typer.testing import CliRunner

from tocmancer.batch import (
    build_kubernetes_manifests,
    parse_batch_config,
    plan_local_jobs,
    render_kubernetes_yaml,
)
from tocmancer.cli import app

runner = CliRunner()

SITES = {
    "sites": [
        {"name": "mlx", "url": "https://x/mlx/", "format": "md"},
        {
            "name": "uv",
            "url": "https://x/uv/",
            "format": "jsonl",
            "exclude": ["/uv/reference/"],
            "max_pages": 50,
        },
    ]
}


def test_parse_batch_config() -> None:
    config = parse_batch_config(SITES)
    assert [site.name for site in config.sites] == ["mlx", "uv"]
    assert config.sites[1].exclude == ["/uv/reference/"]
    assert config.sites[1].max_pages == 50


def test_parse_rejects_missing_url() -> None:
    with pytest.raises(ValueError, match="url"):
        parse_batch_config({"sites": [{"name": "x"}]})


def test_parse_rejects_duplicate_names() -> None:
    with pytest.raises(ValueError, match="Duplicate"):
        parse_batch_config({"sites": [{"name": "x", "url": "a"}, {"name": "x", "url": "b"}]})


def test_parse_rejects_empty() -> None:
    with pytest.raises(ValueError, match="non-empty"):
        parse_batch_config({"sites": []})


def test_local_planning_builds_commands() -> None:
    config = parse_batch_config(SITES)
    jobs = plan_local_jobs(config, out=Path("./out"))
    uv_command = jobs[1]["command"]
    assert uv_command[:3] == ["tocmancer", "docs", "https://x/uv/"]
    assert "--exclude" in uv_command and "/uv/reference/" in uv_command
    assert "--max-pages" in uv_command


def test_kubernetes_manifests_shape() -> None:
    config = parse_batch_config(SITES)
    manifests = build_kubernetes_manifests(config)
    kinds = [m["kind"] for m in manifests]
    assert kinds == ["PersistentVolumeClaim", "ConfigMap", "Job", "Job"]
    job = manifests[2]
    assert job["spec"]["backoffLimit"] == 2
    pod = job["spec"]["template"]["spec"]
    assert pod["restartPolicy"] == "Never"
    container = pod["containers"][0]
    assert container["resources"]["requests"]["cpu"]
    assert container["resources"]["limits"]["memory"]
    assert container["command"][:2] == ["tocmancer", "docs"]


def test_render_kubernetes_yaml_roundtrips() -> None:
    config = parse_batch_config(SITES)
    docs = list(yaml.safe_load_all(render_kubernetes_yaml(config)))
    assert {d["kind"] for d in docs} == {"PersistentVolumeClaim", "ConfigMap", "Job"}


def test_cli_kubernetes_requires_dry_run(tmp_path: Path) -> None:
    sites = tmp_path / "sites.yaml"
    sites.write_text(yaml.safe_dump(SITES), encoding="utf-8")
    result = runner.invoke(app, ["batch", str(sites), "--executor", "kubernetes"])
    assert result.exit_code != 0
    assert "dry-run" in result.output


def test_cli_kubernetes_dry_run_emits_yaml(tmp_path: Path) -> None:
    sites = tmp_path / "sites.yaml"
    sites.write_text(yaml.safe_dump(SITES), encoding="utf-8")
    result = runner.invoke(app, ["batch", str(sites), "--executor", "kubernetes", "--dry-run"])
    assert result.exit_code == 0
    assert "kind: Job" in result.output


def test_cli_local_dry_run_lists_commands(tmp_path: Path) -> None:
    sites = tmp_path / "sites.yaml"
    sites.write_text(yaml.safe_dump(SITES), encoding="utf-8")
    result = runner.invoke(app, ["batch", str(sites), "--dry-run"])
    assert result.exit_code == 0
    assert "tocmancer docs https://x/mlx/" in result.output
