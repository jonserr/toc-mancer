"""Recipe registry: built-in loading, parsing, command construction, merging."""

from pathlib import Path

import pytest

from tocmancer.recipes import (
    list_recipes,
    load_recipe,
    recipe_command,
    recipe_config,
)

EXPECTED_BUILTINS = {
    "mlx",
    "fastapi",
    "docker",
    "kubernetes",
    "uv",
    "polars",
    "duckdb",
    "nextflow",
    "transformers",
    "gatk",
}


def test_builtin_recipes_load() -> None:
    names = {recipe.name for recipe in list_recipes()}
    assert names >= EXPECTED_BUILTINS


def test_builtin_recipes_have_required_fields() -> None:
    for recipe in list_recipes():
        assert recipe.start_url.startswith("http")
        assert recipe.format in {"md", "txt", "html", "jsonl", "pdf", "search-index"}


def test_load_recipe_unknown_raises() -> None:
    with pytest.raises(KeyError):
        load_recipe("does-not-exist")


def test_recipe_config_merges_scope_and_selectors() -> None:
    recipe = load_recipe("fastapi")
    config = recipe_config(recipe)
    assert config.site.include == recipe.include
    assert config.site.exclude == recipe.exclude
    assert config.selectors.content  # non-empty content selectors
    assert config.adapter == "mkdocs"


def test_recipe_command_is_a_docs_invocation() -> None:
    recipe = load_recipe("mlx")
    command = recipe_command(recipe, output_format="pdf")
    assert command.startswith("tocmancer docs")
    assert "--format pdf" in command
    assert recipe.start_url in command


def test_extra_dir_recipe_overrides_and_parses(tmp_path: Path) -> None:
    (tmp_path / "custom.yaml").write_text(
        "name: custom\n"
        "start_url: https://example.test/docs/\n"
        "adapter: generic\n"
        "include:\n  - /docs/\n"
        "selectors:\n  content:\n    - main\n",
        encoding="utf-8",
    )
    recipes = {recipe.name: recipe for recipe in list_recipes(extra_dir=tmp_path)}
    assert "custom" in recipes
    assert recipes["custom"].include == ["/docs/"]


def test_recipe_missing_start_url_raises(tmp_path: Path) -> None:
    (tmp_path / "broken.yaml").write_text("name: broken\n", encoding="utf-8")
    with pytest.raises(ValueError, match="start_url"):
        list_recipes(extra_dir=tmp_path)
