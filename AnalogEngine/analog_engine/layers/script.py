"""ScriptLayer: a user script turns its source files into columns. LayerContext is what it gets.

transform(ctx) may return any of these; the engine aligns them with the cells table:

    {column: values}                  one value per row of ctx.cells (or a (nrows, ncols) grid array)
    DataFrame with a cell_id column   joined on cell_id; cells without a row get NaN
    DataFrame with lat / lon columns  points binned into cells, reduced with the layer's `agg`
    xarray DataArray / Dataset        georeferenced raster, regridded onto the grid; a Dataset gives
                                      one column per variable, a DataArray is named by its .name, or
                                      one column per band in OUTPUTS order

The columns returned must be exactly the script's OUTPUTS.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from functools import cached_property
from pathlib import Path
from typing import Any, override

import numpy as np
import numpy.typing as npt
import pandas as pd
import xarray as xr
from rasterio.enums import Resampling

from ..common import Columns, FloatArray, IntArray
from ..grid import Grid
from .base import Layer
from .points import nearest_km, proximity_ramp


class LayerContext:
    """Everything a script may use. ctx.cells is the table built so far: read it, don't change it."""

    target: str
    layer: str
    grid: Grid
    cells: pd.DataFrame
    files: list[Path]
    params: Any
    resampling: Resampling

    def __init__(self, target: str, layer: str, grid: Grid, cells: pd.DataFrame, files: Sequence[Path],
                 params: Any, resampling: Resampling = Resampling.average,
                 cache_root: Path | None = None) -> None:
        self.target, self.layer, self.grid = target, layer, grid
        self.cells = cells.copy(deep=False)
        self.files = [Path(f) for f in files]
        self.params = params
        self.resampling = resampling
        self._cache_root = cache_root

    @property
    def cell_ids(self) -> IntArray:
        return self.cells["cell_id"].to_numpy(dtype=np.int64)

    @cached_property
    def cache_dir(self) -> Path:
        """A folder this layer may keep intermediate files in (created on first use)."""
        if self._cache_root is None:
            raise RuntimeError("this context has no cache folder")
        d = self._cache_root / self.target / self.layer
        d.mkdir(parents=True, exist_ok=True)
        return d

    # ------------------------------------------------------------------ helpers
    def regrid(self, da: xr.DataArray, resampling: Resampling | None = None) -> FloatArray:
        """A georeferenced 2-D raster -> one value per row of ctx.cells."""
        full = self.grid.regrid(da, resampling or self.resampling)
        return full.ravel()[self.cell_ids]

    def at_cells(self, full: npt.ArrayLike) -> npt.NDArray[Any]:
        """A (nrows, ncols) array on the grid -> one value per row of ctx.cells."""
        arr = np.asarray(full)
        if arr.shape != (self.grid.nrows, self.grid.ncols):
            raise ValueError(f"expected shape {(self.grid.nrows, self.grid.ncols)}, got {arr.shape}")
        return arr.ravel()[self.cell_ids]

    def points_distance(self, lat: npt.ArrayLike, lon: npt.ArrayLike, column: str,
                        ramp_km: tuple[float, float] = (25, 100)) -> Columns:
        """dist_<column>_km and <column>_prox to the nearest of the points (great circle)."""
        lat_a = np.asarray(pd.to_numeric(pd.Series(lat), errors="coerce"), np.float64)
        lon_a = np.asarray(pd.to_numeric(pd.Series(lon), errors="coerce"), np.float64)
        ok = ~(np.isnan(lat_a) | np.isnan(lon_a))
        if not ok.any():
            raise ValueError(f"{self.layer}: no points with coordinates")
        dist = nearest_km(self.cells["lat"], self.cells["lon"], lat_a[ok], lon_a[ok], self.grid.radius_km)
        return {f"dist_{column}_km": dist, f"{column}_prox": proximity_ramp(dist, *ramp_km)}


# ----------------------------------------------------------------------------- result -> columns
def normalize(result: Any, ctx: LayerContext, outputs: Sequence[str], agg: str = "mean") -> Columns:
    """Any allowed script result -> {column: values aligned with ctx.cells}, exactly `outputs`."""
    n = len(ctx.cells)
    if isinstance(result, xr.Dataset):
        cols: Columns = {str(v): ctx.regrid(result[v]) for v in result.data_vars}
    elif isinstance(result, xr.DataArray):
        cols = _from_dataarray(result, ctx, outputs)
    elif isinstance(result, pd.DataFrame):
        cols = _from_frame(result, ctx, agg)
    elif isinstance(result, Mapping):
        cols = {}
        for col, v in result.items():
            arr = np.asarray(v)
            if arr.shape == (ctx.grid.nrows, ctx.grid.ncols) and arr.shape != (n,):
                arr = ctx.at_cells(arr)
            if arr.shape != (n,):
                raise ValueError(f"{ctx.layer}.{col}: got shape {arr.shape}, expected ({n},)")
            cols[str(col)] = arr
    else:
        raise TypeError(f"{ctx.layer}: transform returned {type(result).__name__}; return a dict of "
                        "columns, a DataFrame (cell_id or lat/lon) or an xarray DataArray / Dataset")

    missing = [c for c in outputs if c not in cols]
    extra = [c for c in cols if c not in outputs]
    if missing or extra:
        raise ValueError(f"{ctx.layer}: script OUTPUTS are {list(outputs)}, but it returned "
                         f"{list(cols)} (missing {missing}, unexpected {extra})")
    return {c: cols[c] for c in outputs}


def _from_dataarray(da: xr.DataArray, ctx: LayerContext, outputs: Sequence[str]) -> Columns:
    if "band" in da.dims and da.sizes["band"] > 1:
        if da.sizes["band"] != len(outputs):
            raise ValueError(f"{ctx.layer}: {da.sizes['band']} bands but OUTPUTS has {len(outputs)} columns")
        return {col: ctx.regrid(da.isel(band=i)) for i, col in enumerate(outputs)}
    name = str(da.name) if da.name is not None else (outputs[0] if len(outputs) == 1 else None)
    if name is None:
        raise ValueError(f"{ctx.layer}: name the DataArray (da.rename('column'))")
    return {name: ctx.regrid(da)}


def _from_frame(df: pd.DataFrame, ctx: LayerContext, agg: str) -> Columns:
    if "cell_id" in df:
        if df["cell_id"].duplicated().any():
            raise ValueError(f"{ctx.layer}: duplicate cell_id rows (aggregate first, or return lat/lon points)")
        joined = df.set_index("cell_id").reindex(ctx.cell_ids)
        return {str(c): joined[c].to_numpy() for c in joined.columns if c not in ("lat", "lon")}
    if "lat" in df and "lon" in df:
        pts = df.dropna(subset=["lat", "lon"])
        ids = ctx.grid.cell_id(pts["lat"], pts["lon"])
        values = pts.drop(columns=["lat", "lon"]).assign(cell_id=ids)
        per_cell = values.groupby("cell_id").agg(agg).reindex(ctx.cell_ids)
        return {str(c): per_cell[c].to_numpy() for c in per_cell.columns}
    raise ValueError(f"{ctx.layer}: a returned DataFrame needs a cell_id column, or lat and lon columns")


class ScriptLayer(Layer):
    """Runs a user script (see recipe/scripts.py) and aligns what it returns with the cells table."""

    def __init__(self, name: str, transform: Any, outputs: Sequence[str], *, target: str,
                 files: Sequence[Path] = (), params: Any = None,
                 resampling: Resampling = Resampling.average, agg: str = "mean",
                 cache_root: Path | None = None, **kw: Any) -> None:
        super().__init__(name, **kw)
        self.transform = transform
        self.outputs = list(outputs)
        self.target = target
        self.files = [Path(f) for f in files]
        self.params = params
        self.resampling = resampling
        self.agg = agg
        self.cache_root = cache_root

    @override
    def compute(self, grid: Grid, cells: pd.DataFrame) -> Columns:
        ctx = LayerContext(self.target, self.name, grid, cells, self.files, self.params,
                           self.resampling, self.cache_root)
        return normalize(self.transform(ctx), ctx, self.outputs, self.agg)
