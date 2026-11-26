"""AnalogEngine: runs the mask layer, keeps the cells it defines, then the other layers in order.

Usually built from a recipe (recipe.build_engine); can also be put together by hand from Layers.
"""

from __future__ import annotations

from collections.abc import Iterable

import numpy as np
import pandas as pd

from .common import BoolArray, SourceRecord
from .grid import Grid
from .layers.base import Layer


class AnalogEngine:
    """Runs the mask layer, keeps the cells it defines, then runs the other layers in order.

    mask    layer whose columns decide which cells exist (all defined = kept), e.g. land on Earth.
            None = every cell of the grid.
    grid    the target's grid (default: Earth 0.5°)
    target  name used in logs and in the sources table
    """

    grid: Grid
    target: str
    mask: Layer | None
    layers: list[Layer]
    cells: pd.DataFrame | None

    def __init__(self, mask: Layer | None = None, grid: Grid | None = None, target: str = "earth") -> None:
        self.grid = grid or Grid()
        self.target = target
        self.mask = mask
        self.layers = []
        self.cells = None

    @property
    def cell_size(self) -> float:
        return self.grid.cell_size

    def _all(self) -> list[Layer]:
        return [*([self.mask] if self.mask else []), *self.layers]

    # ------------------------------------------------------------------ registry
    def addLayer(self, layer: Layer) -> AnalogEngine:
        if any(l.name == layer.name for l in self._all()):
            raise ValueError(f"a layer named {layer.name!r} is already registered")
        self.layers.append(layer)
        return self

    def addLayers(self, *layers: Layer) -> AnalogEngine:
        for layer in layers:
            _ = self.addLayer(layer)
        return self

    def source_records(self) -> list[SourceRecord]:
        return [
            {"target": self.target, "layer": l.name, "type": type(l).__name__, "source": l.source}
            for l in self._all()
        ]

    def sources(self) -> pd.DataFrame:
        """Every layer with its type and source URL."""
        return pd.DataFrame(self.source_records())

    # ------------------------------------------------------------------ build
    def compile(self) -> pd.DataFrame:
        """Build the master table: one row per kept cell, one column per layer output."""
        cells = self._mask_cells()
        for layer in self.layers:
            _ = self._apply(layer, cells)
        cells.attrs["sources"] = self.source_records()
        cells.attrs["target"] = self.target
        cells.attrs["grid"] = self.grid.meta()
        self.cells = cells
        return cells

    def _mask_cells(self) -> pd.DataFrame:
        """Mask layer on the full grid; cells where all its columns are defined. Percentiles after masking."""
        full = self.grid.frame()
        if self.mask is None:
            print(f"{self.target}: all {self.grid.size:,} cells ({self.grid.cell_size:g}°)")
            return full
        values = self.mask.compute(self.grid, full)
        keep: BoolArray = np.logical_and.reduce(
            [~np.isnan(np.asarray(v, dtype=np.float64)) for v in values.values()]
        )
        cells = pd.DataFrame(full.loc[keep]).reset_index(drop=True)
        for col, v in values.items():
            cells[col] = np.asarray(v)[keep]
        _add_percentiles(self.mask, cells, values)
        print(f"{self.target}: {len(cells):,} of {self.grid.size:,} cells kept by {self.mask.name} "
              f"({self.grid.cell_size:g}°)")
        return cells

    def _apply(self, layer: Layer, cells: pd.DataFrame) -> list[str]:
        print(f"→ {layer.name} ...", flush=True)
        values = layer.compute(self.grid, cells)
        clash = [c for c in values if c in cells and not layer.overwrite]
        if clash:
            raise ValueError(
                f"{layer.name}: columns {clash} already exist (pass overwrite=True to replace)"
            )
        for col, v in values.items():
            arr = np.asarray(v)
            if arr.shape != (len(cells),):
                raise ValueError(
                    f"{layer.name}.{col}: got shape {arr.shape}, expected ({len(cells)},)"
                )
            cells[col] = arr
        _add_percentiles(layer, cells, values)
        print(f"  + {', '.join(values)}")
        return list(values)


def _add_percentiles(layer: Layer, cells: pd.DataFrame, columns: Iterable[str]) -> None:
    for col in layer.percentile_columns(columns):
        cells[f"{col}_p"] = cells[col].rank(pct=True)  # NaN stays NaN
