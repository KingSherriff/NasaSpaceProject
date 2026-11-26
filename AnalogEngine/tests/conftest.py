"""Shared fixtures: a tiny world on a coarse grid, so recipe tests run in seconds."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import numpy as np
import pytest
import rasterio
from rasterio.transform import from_origin


def write_tif(path: Path, data: np.ndarray, res: float, nodata: float | None = -9999.0) -> Path:
    """Global EPSG:4326 GeoTIFF; data is (bands, rows, cols) or (rows, cols), row 0 = north."""
    data = data[None] if data.ndim == 2 else data
    path.parent.mkdir(parents=True, exist_ok=True)
    with rasterio.open(path, "w", driver="GTiff", height=data.shape[1], width=data.shape[2],
                       count=data.shape[0], dtype="float32", crs="EPSG:4326",
                       transform=from_origin(-180, 90, res, res), nodata=nodata) as dst:
        dst.write(data.astype("float32"))
    return path


@pytest.fixture
def world(tmp_path: Path) -> dict[str, Any]:
    """raw/ with a 5° 'temperature' raster (south half = ocean / nodata) and a 2-band raster."""
    raw = tmp_path / "raw"
    rows, cols = 36, 72  # 5° pixels
    lat = 90 - 5 * (np.arange(rows) + 0.5)
    temp = np.repeat((30 - np.abs(lat) / 2)[:, None], cols, axis=1)
    temp[rows // 2:] = -9999.0  # southern hemisphere = "ocean"
    write_tif(raw / "clim" / "temp.tif", temp, 5)
    bands = np.stack([np.full((rows, cols), 10.0), np.full((rows, cols), 5.0)])
    write_tif(raw / "cover" / "cover.tif", bands, 5, nodata=None)
    scripts = tmp_path / "scripts"
    scripts.mkdir()
    return {"raw": raw, "scripts": scripts, "tmp": tmp_path}


def recipe_dict(layers: list[dict[str, Any]], **target: Any) -> dict[str, Any]:
    return {
        "name": "test",
        "sources": {"clim": {"type": "local"}, "cover": {"type": "local"}},
        "targets": {"earth": {"radius_km": 6371, "cell_deg": 10, "mask": "temp", **target,
                              "layers": [{"name": "temp", "source": "clim",
                                          "transform": {"type": "raster", "file": "temp.tif",
                                                        "columns": {"temp": 1}},
                                          "percentiles": True},
                                         *layers]}},
    }
