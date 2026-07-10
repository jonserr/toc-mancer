"""Recipe loading, listing, and command construction."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

import yaml

from tocmancer.config import TocMancerConfig, config_from_mapping


@dataclass(slots=True)
class Recipe:
    name: str
    start_url: str
    description: str = ""
    format: str = "md"
    adapter: str | None = None
    include: list[str] = field(default_factory=list)
    exclude: list[str] = field(default_factory=list)
    selectors: dict[str, list[str]] = field(default_factory=dict)
    render_js: bool = False
    max_pages: int | None = None
    notes: str = ""


def builtin_recipes_dir() -> Path:
    return Path(__file__).parent / "data"


def _recipe_from_mapping(data: dict, *, source: Path) -> Recipe:
    name = data.get("name") or source.stem
    start_url = data.get("start_url")
    if not start_url:
        raise ValueError(f"Recipe {source.name} is missing required field: start_url")
    selectors = data.get("selectors") or {}
    return Recipe(
        name=str(name),
        start_url=str(start_url),
        description=str(data.get("description") or ""),
        format=str(data.get("format") or "md"),
        adapter=data.get("adapter") or None,
        include=[str(item) for item in data.get("include") or []],
        exclude=[str(item) for item in data.get("exclude") or []],
        selectors={
            "toc": [str(item) for item in selectors.get("toc") or []],
            "content": [str(item) for item in selectors.get("content") or []],
        },
        render_js=bool(data.get("render_js", False)),
        max_pages=data.get("max_pages"),
        notes=str(data.get("notes") or ""),
    )


def list_recipes(extra_dir: Path | None = None) -> list[Recipe]:
    recipes: dict[str, Recipe] = {}
    directories = [builtin_recipes_dir()]
    if extra_dir is not None:
        directories.append(extra_dir)
    for directory in directories:
        if not directory.exists():
            continue
        for path in sorted(directory.glob("*.yaml")):
            data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
            recipe = _recipe_from_mapping(data, source=path)
            recipes[recipe.name] = recipe
    return sorted(recipes.values(), key=lambda recipe: recipe.name)


def load_recipe(name: str, extra_dir: Path | None = None) -> Recipe:
    for recipe in list_recipes(extra_dir):
        if recipe.name == name:
            return recipe
    available = ", ".join(recipe.name for recipe in list_recipes(extra_dir)) or "none"
    raise KeyError(f"Unknown recipe: {name} (available: {available})")


def recipe_config(recipe: Recipe) -> TocMancerConfig:
    """Merge a recipe's selectors/scope/adapter into a crawl config."""
    return config_from_mapping(
        {
            "site": {"include": recipe.include, "exclude": recipe.exclude},
            "selectors": recipe.selectors,
            "adapter": recipe.adapter,
        }
    )


def recipe_command(recipe: Recipe, *, output_format: str | None = None, out: str = "./out") -> str:
    """The equivalent `tocmancer docs` command for display purposes."""
    parts = [
        "tocmancer docs",
        f'"{recipe.start_url}"',
        f"--format {output_format or recipe.format}",
        f"--out {out}",
        f"--name {recipe.name}",
    ]
    parts.extend(f"--include {pattern}" for pattern in recipe.include)
    parts.extend(f"--exclude {pattern}" for pattern in recipe.exclude)
    if recipe.max_pages:
        parts.append(f"--max-pages {recipe.max_pages}")
    if recipe.render_js:
        parts.append("--render-js")
    return " ".join(parts)
