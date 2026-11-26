"""Analog Engine: builds per-cell tables for each target (Earth, Moon, Mars, ...) from a recipe.

    recipe = load_recipe("recipes/default.yaml")      # targets, cell sizes, layers (source + transform)
    check_recipe(recipe)                               # instant: columns, scripts, expressions
    cells = build_engine(recipe, "earth").compile()

A recipe (recipe/models.py) lists targets; each has a cell size and layers. A layer is a source
(where its files come from) and a transform: a built-in (raster, terrain, derived, points_distance)
or a user script from transforms/ (layers/script.py has the script contract). Every layer turns its
source into columns on the target's grid (cell_id = row * ncols + col, row 0 = north). The mask
layer runs first and decides which cells exist (non-NaN); the others run in order, so a layer can
use any column added before it. Rows are never dropped after the mask.

Layers can also be put together by hand:

    engine = AnalogEngine(mask=RasterLayer("worldclim_bio1", wc / "wc2.1_10m_bio_1.tif", {"temp": 1}))
    engine.addLayers(DerivedLayer("barren", {"barren": parse("barren_pct.fillna(0) / 100")}))

Run the whole pipeline:  python -m analog_engine   (see pipeline.py for the steps)

Package layout
    config.py       paths and shared settings (ANALOG_DATA, default recipe, transforms folder)
    common.py       constants and type aliases
    grid.py         Grid: cell ids, centres, regridding, for any body
    terrain.py      slope / TRI / block statistics (pure numpy, any body)
    layers/         one file per layer type (base, raster, points, derived, terrain, script)
    engine.py       AnalogEngine: runs the layers into the cells table
    recipe/         recipe format (models), safe expressions, user scripts, recipe -> engine, check
    downloads.py    every raw-data download (skips files on disk)
    filters.py      screening filter registry
    planets.py      Moon / Mars DEM terrain tables + reference sites
    likeness.py     Moon / Mars terrain likeness of Earth cells
    scoring/        scoring core + one file per application (cave, rover, spacewalk, craters)
    validation.py   known analog sites checks
    export.py       small JSON exports;  frontend.py: frontend_cells.json + contract check
    plots.py        quick-look maps
    pipeline.py     the steps (download, planets, base, score, frontend)
"""

from .common import R_EARTH_KM
from .engine import AnalogEngine
from .grid import Grid
from .layers import DerivedLayer, Layer, LayerContext, PointDistanceLayer, RasterLayer, ScriptLayer, TerrainLayer
from .pipeline import run
from .recipe import Recipe, build_engine, check_recipe, load_recipe, parse

__all__ = [
    "AnalogEngine",
    "Grid",
    "Layer",
    "RasterLayer",
    "PointDistanceLayer",
    "DerivedLayer",
    "TerrainLayer",
    "ScriptLayer",
    "LayerContext",
    "Recipe",
    "load_recipe",
    "check_recipe",
    "build_engine",
    "parse",
    "run",
    "R_EARTH_KM",
]
