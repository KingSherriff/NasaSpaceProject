"""Recipe -> AnalogEngine for one target: built-in transforms and scripts become Layer objects.

    engine = build_engine(load_recipe(DEFAULT_RECIPE), "earth")
    cells = engine.compile()
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path

import pandas as pd
from rasterio.enums import Resampling

from ..config import CACHE, RAW, TRANSFORMS
from ..engine import AnalogEngine
from ..grid import Grid
from ..layers import DerivedLayer, Layer, PointDistanceLayer, RasterLayer, ScriptLayer, TerrainLayer
from . import models as m
from .expr import parse
from .scripts import load_script

BASE_COLUMNS: tuple[str, ...] = ("cell_id", "lat", "lon")
"""Columns every cells table has before any layer runs."""


# ----------------------------------------------------------------------------- static analysis
@dataclass(frozen=True)
class LayerIO:
    """What a layer reads from the table and what it adds, known without running it."""

    requires: frozenset[str]
    values: tuple[str, ...]  # the columns the transform makes
    percentiles: tuple[str, ...]  # the <col>_p columns added for them

    @property
    def outputs(self) -> tuple[str, ...]:
        return (*self.values, *self.percentiles)


def layer_io(layer: m.Layer, scripts_dirs: Sequence[Path] = (TRANSFORMS,)) -> LayerIO:
    t = layer.transform
    requires: set[str] = set()
    match t:
        case m.RasterTransform():
            values = list(t.columns)
        case m.TerrainTransform():
            values = list(TerrainLayer.COLUMNS)
        case m.PointsTransform():
            values = [f"dist_{t.column}_km", f"{t.column}_prox"]
        case m.DerivedTransform():
            values = []
            for col, src in t.columns.items():
                requires |= parse(src).names - set(values)
                values.append(col)
        case m.ScriptTransform():
            script = load_script(t.script, scripts_dirs)
            values = script.outputs(t.params)
            requires |= set(script.requires)
    return LayerIO(frozenset(requires), tuple(values),
                   tuple(f"{c}_p" for c in percentile_columns(layer, values)))


def percentile_columns(layer: m.Layer, values: Sequence[str]) -> list[str]:
    if layer.percentiles is True:
        return list(values)
    if layer.percentiles is False:
        return []
    return list(layer.percentiles)


def run_order(target: m.Target) -> list[m.Layer]:
    """The mask layer first, then the others in recipe order."""
    if target.mask is None:
        return list(target.layers)
    mask = next(l for l in target.layers if l.name == target.mask)
    return [mask, *(l for l in target.layers if l is not mask)]


# ----------------------------------------------------------------------------- files
def source_dir(recipe: m.Recipe, layer: m.Layer, raw: Path = RAW) -> Path | None:
    src = recipe.source_of(layer)
    return None if src is None else raw / src[0]


def layer_files(recipe: m.Recipe, layer: m.Layer, raw: Path = RAW) -> list[Path]:
    """The files a layer reads (sorted), [] when its source has none on disk yet."""
    folder = source_dir(recipe, layer, raw)
    if folder is None:
        return []
    t = layer.transform
    match t:
        case m.RasterTransform():
            found = sorted(folder.glob(t.file))
            return [] if not found else [found[-1] if t.pick == "last" else found[0]]
        case m.TerrainTransform():
            return sorted(folder.glob(t.files))
        case m.PointsTransform():
            return sorted(folder.glob(t.file))[:1]
        case _:
            return sorted(p for p in folder.rglob("*") if p.is_file() and p.suffix != ".part") if folder.is_dir() else []


# ----------------------------------------------------------------------------- engine
def make_layer(recipe: m.Recipe, target: str, layer: m.Layer, files: Sequence[Path],
               scripts_dirs: Sequence[Path] = (TRANSFORMS,), cache_root: Path = CACHE) -> Layer:
    """One recipe layer -> the Layer object the engine runs."""
    kw = {"source": layer.cite or _url(recipe, layer), "percentiles": layer.percentiles,
          "overwrite": layer.overwrite}
    resampling = Resampling[layer.resampling]
    t = layer.transform
    match t:
        case m.RasterTransform():
            return RasterLayer(layer.name, files[0], t.columns, subdataset=t.subdataset,
                               nodata=t.nodata, resampling=resampling, **kw)
        case m.TerrainTransform():
            return TerrainLayer(layer.name, files, n_jobs=t.n_jobs, **kw)
        case m.DerivedTransform():
            return DerivedLayer(layer.name, {col: parse(src) for col, src in t.columns.items()}, **kw)
        case m.PointsTransform():
            return PointDistanceLayer(layer.name, _points_loader(files[0], t), t.column,
                                      lat_col=t.lat_col, lon_col=t.lon_col, ramp_km=t.ramp_km, **kw)
        case m.ScriptTransform():
            script = load_script(t.script, scripts_dirs)
            return ScriptLayer(layer.name, script.transform, script.outputs(t.params), target=target,
                               files=files, params=script.parse_params(t.params),
                               resampling=resampling, agg=t.agg, cache_root=cache_root, **kw)
    raise TypeError(f"unknown transform {t!r}")


def _points_loader(path: Path, t: m.PointsTransform):  # noqa: ANN202
    where = parse(t.where) if t.where else None

    def load() -> pd.DataFrame:
        pts = pd.read_csv(path)
        return pts[where(pts).astype(bool)] if where is not None else pts

    return load


def _url(recipe: m.Recipe, layer: m.Layer) -> str:
    src = recipe.source_of(layer)
    if src is None:
        return ""
    spec = src[1]
    return str(getattr(spec, "url", None) or getattr(spec, "endpoint", None)
               or getattr(spec, "concept_id", None) or getattr(spec, "short_name", None) or "")


def build_engine(recipe: m.Recipe, target: str, raw: Path = RAW,
                 scripts_dirs: Sequence[Path] = (TRANSFORMS,), cache_root: Path = CACHE) -> AnalogEngine:
    """The engine for one target, from the files on disk.

    An optional layer whose files are missing is skipped, and so is every optional layer that needs
    a column only a skipped layer would add. A required layer in that position is an error.
    """
    from .check import check_recipe, raise_on_errors

    raise_on_errors(check_recipe(recipe, scripts_dirs=scripts_dirs), f"recipe {recipe.name!r}")
    spec = recipe.targets[target]
    grid = Grid(spec.grid_deg, radius_km=spec.radius_km)
    available = set(BASE_COLUMNS)
    mask: Layer | None = None
    layers: list[Layer] = []
    skipped: list[str] = []

    for layer in run_order(spec):
        io = layer_io(layer, scripts_dirs)
        files = layer_files(recipe, layer, raw)
        reason = None
        if recipe.source_of(layer) is not None and not files:
            reason = f"no files in {source_dir(recipe, layer, raw)} (run the download step)"
        elif missing := sorted(io.requires - available):
            reason = f"needs columns {missing}"
        if reason:
            if not layer.optional or layer.name == spec.mask:  # no mask would silently keep every cell
                raise ValueError(f"{target}.{layer.name}: {reason}")
            skipped.append(f"{layer.name} ({reason})")
            continue
        obj = make_layer(recipe, target, layer, files, scripts_dirs, cache_root)
        if layer.name == spec.mask:
            mask = obj
        else:
            layers.append(obj)
        available |= set(io.outputs)

    for s in skipped:
        print(f"! {target}: skipped optional layer {s}")
    return AnalogEngine(mask=mask, grid=grid, target=target).addLayers(*layers)
