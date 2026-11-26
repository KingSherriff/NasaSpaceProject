"""Check a recipe without computing anything: format, column references, scripts, (optionally) files.

Meant to be instant, so the frontend panel can show "rover.gate uses `barren`, which no layer makes"
while the user types. Returns a list of issues (path, message, level) rather than raising.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any, Literal

from pydantic import ValidationError

from ..config import TRANSFORMS
from . import models as m
from .build import BASE_COLUMNS, LayerIO, layer_files, layer_io, run_order, source_dir
from .scripts import ScriptError, load_script


@dataclass(frozen=True)
class Issue:
    path: str  # e.g. "targets.earth.layers[3].transform.columns"
    message: str
    level: Literal["error", "warning"] = "error"

    def as_dict(self) -> dict[str, str]:
        return asdict(self)

    def __str__(self) -> str:
        return f"{self.level}: {self.path}: {self.message}"


def check_recipe(recipe: m.Recipe | Mapping[str, Any], scripts_dirs: Sequence[Path] = (TRANSFORMS,),
                 raw: Path | None = None) -> list[Issue]:
    """All problems of a recipe (a Recipe or its raw dict). raw = also check the files on disk."""
    if not isinstance(recipe, m.Recipe):
        try:
            recipe = m.Recipe.model_validate(recipe)
        except ValidationError as e:
            return [Issue(_loc(err["loc"]), err["msg"]) for err in e.errors()]
    issues: list[Issue] = []
    for name, target in recipe.targets.items():
        issues += _check_target(recipe, name, target, scripts_dirs, raw)
    return issues


def raise_on_errors(issues: Sequence[Issue], what: str = "recipe") -> None:
    for i in issues:
        if i.level == "warning":
            print(f"! {i}")
    errors = [i for i in issues if i.level == "error"]
    if errors:
        raise ValueError(f"{what} has {len(errors)} error(s):\n" + "\n".join(f"  {i}" for i in errors))


def _loc(loc: Sequence[str | int]) -> str:
    out = ""
    for part in loc:
        out += f"[{part}]" if isinstance(part, int) else (f".{part}" if out else str(part))
    return out


def _check_target(recipe: m.Recipe, tname: str, target: m.Target, scripts_dirs: Sequence[Path],
                  raw: Path | None) -> list[Issue]:
    issues: list[Issue] = []
    index = {l.name: i for i, l in enumerate(target.layers)}
    optional = {l.name: l.optional for l in target.layers}
    path = lambda l: f"targets.{tname}.layers[{index[l.name]}]"  # noqa: E731

    ios: dict[str, LayerIO] = {}
    for layer in target.layers:
        try:
            if isinstance(layer.transform, m.ScriptTransform):  # params checked by the script's model
                load_script(layer.transform.script, scripts_dirs).parse_params(layer.transform.params)
            ios[layer.name] = layer_io(layer, scripts_dirs)
        except (ScriptError, ValidationError, ValueError) as e:
            issues.append(Issue(f"{path(layer)}.transform", str(e)))

    available: dict[str, str] = {c: "grid" for c in BASE_COLUMNS}  # column -> layer that made it
    order = run_order(target)
    for pos, layer in enumerate(order):
        io = ios.get(layer.name)
        if io is None:
            continue
        p = path(layer)
        if layer.name == target.mask and io.requires:
            issues.append(Issue(p, f"the mask layer runs first, so it cannot use columns {sorted(io.requires)}"))
        for col in sorted(io.requires - set(available)):
            later = [l.name for l in order[pos + 1:] if l.name in ios and col in ios[l.name].outputs]
            hint = f"; layer {later[0]!r} makes it, move it earlier" if later else "; no layer makes it"
            issues.append(Issue(f"{p}.transform", f"uses column {col!r}, which no earlier layer makes{hint}"))
        if not layer.optional:
            from_optional = sorted({available[c] for c in io.requires & set(available)
                                    if optional.get(available[c], False)})
            if from_optional:
                issues.append(Issue(p, f"needs optional layer(s) {from_optional}: fails if they are skipped "
                                       "(make this layer optional too)", "warning"))

        clash = [c for c in io.outputs if c in available]
        if clash and not layer.overwrite:
            issues.append(Issue(f"{p}.transform", f"columns {clash} already exist (made by "
                                f"{sorted({available[c] for c in clash})}); set overwrite: true to replace them"))
        if layer.overwrite and not clash:
            issues.append(Issue(f"{p}.overwrite", "overwrite is set but no existing column is replaced", "warning"))
        if isinstance(layer.percentiles, list):
            bad = [c for c in layer.percentiles if c not in io.values]
            if bad:
                issues.append(Issue(f"{p}.percentiles", f"{bad} are not columns of this layer"))

        if raw is not None and recipe.source_of(layer) is not None and not layer_files(recipe, layer, raw):
            issues.append(Issue(f"{p}.source", f"no files in {source_dir(recipe, layer, raw)} yet",
                                "warning" if layer.optional else "error"))
        for c in io.outputs:
            available[c] = layer.name
    return issues
