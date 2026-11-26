from __future__ import annotations

import textwrap
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
import pytest
from conftest import recipe_dict, write_tif
from pydantic import ValidationError

from analog_engine.config import DEFAULT_RECIPE
from analog_engine.recipe import Recipe, build_engine, check_recipe, load_recipe, schema


def script(world: dict[str, Any], name: str, body: str) -> None:
    (world["scripts"] / f"{name}.py").write_text(textwrap.dedent(body))


def build(world: dict[str, Any], d: dict[str, Any]) -> pd.DataFrame:
    recipe = Recipe.model_validate(d)
    engine = build_engine(recipe, "earth", raw=world["raw"], scripts_dirs=[world["scripts"]],
                          cache_root=world["tmp"] / "cache")
    return engine.compile()


def errors(world: dict[str, Any], d: dict[str, Any]) -> list[str]:
    return [str(i) for i in check_recipe(d, scripts_dirs=[world["scripts"]]) if i.level == "error"]


# ----------------------------------------------------------------------------- models
def test_default_recipe_is_valid() -> None:
    recipe = load_recipe(DEFAULT_RECIPE)
    assert recipe.targets["earth"].grid_deg == 0.5
    assert [i for i in check_recipe(recipe) if i.level == "error"] == []


def test_schema_has_every_transform() -> None:
    text = str(schema())
    for t in ("raster", "terrain", "derived", "points_distance", "script"):
        assert f"'{t}'" in text


def test_cell_size() -> None:
    base = {"radius_km": 1737.4, "layers": []}
    d = {"name": "x", "targets": {"moon": {**base, "cell_km": 55}}}
    deg = Recipe.model_validate(d).targets["moon"].grid_deg
    assert 180 / deg == round(180 / deg) and abs(deg * np.pi * 1737.4 / 180 - 55) < 2
    for bad in ({**base, "cell_deg": 0.7}, {**base}, {**base, "cell_deg": 1, "cell_km": 30}):
        with pytest.raises(ValidationError):
            Recipe.model_validate({"name": "x", "targets": {"moon": bad}})


def test_format_errors_are_issues(world: dict[str, Any]) -> None:
    d = recipe_dict([{"name": "bad", "transform": {"type": "derived", "columns": {"x": "a and b"}}},
                     {"name": "raster_without_source",
                      "transform": {"type": "raster", "file": "x.tif", "columns": {"x": 1}}}])
    msgs = errors(world, d)
    assert any("layers[1]" in m and "&" in m for m in msgs)
    assert any("layers[2]" in m and "needs a source" in m for m in msgs)


def test_unknown_source_and_mask() -> None:
    d = recipe_dict([{"name": "x", "source": "nope", "transform": {"type": "raster", "file": "a",
                                                                   "columns": {"x": 1}}}], mask="ghost")
    with pytest.raises(ValidationError, match="mask"):
        Recipe.model_validate(d)


# ----------------------------------------------------------------------------- check
def test_check_column_order(world: dict[str, Any]) -> None:
    d = recipe_dict([
        {"name": "uses_later", "transform": {"type": "derived", "columns": {"y": "x * 2"}}},
        {"name": "makes_x", "transform": {"type": "derived", "columns": {"x": "temp + 1"}}},
        {"name": "uses_nothing", "transform": {"type": "derived", "columns": {"z": "ghost + 1"}}},
        {"name": "clash", "transform": {"type": "derived", "columns": {"temp": "temp * 2"}}},
    ])
    msgs = errors(world, d)
    assert any("'x'" in m and "makes_x" in m and "move it earlier" in m for m in msgs)
    assert any("'ghost'" in m and "no layer makes it" in m for m in msgs)
    assert any("already exist" in m and "overwrite" in m for m in msgs)


def test_check_files(world: dict[str, Any]) -> None:
    d = recipe_dict([{"name": "missing", "source": "cover", "optional": True,
                      "transform": {"type": "raster", "file": "nothing*.tif", "columns": {"m": 1}}}])
    issues = check_recipe(d, raw=world["raw"])
    assert [i.level for i in issues if "missing" in i.path or "layers[1]" in i.path] == ["warning"]


def test_check_script_params(world: dict[str, Any]) -> None:
    script(world, "scaled", """
        from pydantic import BaseModel
        OUTPUTS = ["scaled"]
        REQUIRES = ["temp"]
        class Params(BaseModel):
            factor: float
        def transform(ctx):
            return {"scaled": ctx.cells["temp"].to_numpy() * ctx.params.factor}
    """)
    ok = recipe_dict([{"name": "s", "transform": {"type": "script", "script": "scaled",
                                                  "params": {"factor": 2}}}])
    assert errors(world, ok) == []
    bad = recipe_dict([{"name": "s", "transform": {"type": "script", "script": "scaled",
                                                   "params": {"factor": "lots"}}}])
    assert any("factor" in m for m in errors(world, bad))
    nope = recipe_dict([{"name": "s", "transform": {"type": "script", "script": "nope"}}])
    assert any("no script 'nope'" in m for m in errors(world, nope))


# ----------------------------------------------------------------------------- build + run
def test_mask_raster_derived(world: dict[str, Any]) -> None:
    cells = build(world, recipe_dict([
        {"name": "cover", "source": "cover",
         "transform": {"type": "raster", "file": "cover.tif", "columns": {"a": 1, "ab": [1, 2]}}},
        {"name": "d", "transform": {"type": "derived", "columns": {"c": "ab - a", "polar": "lat.abs() > 75"}}},
    ]))
    assert len(cells) == 36 * 18 // 2  # northern half only (south is nodata)
    assert (cells.lat > 0).all()
    assert list(cells.columns) == ["cell_id", "lat", "lon", "temp", "temp_p", "a", "ab", "c", "polar"]
    assert np.allclose(cells.a, 10) and np.allclose(cells.c, 5)
    assert cells.temp_p.between(0, 1).all()


def test_no_mask_means_every_cell(world: dict[str, Any]) -> None:
    d = recipe_dict([])
    d["targets"]["earth"]["mask"] = None
    cells = build(world, d)
    assert len(cells) == 36 * 18 and cells.temp.isna().sum() == 36 * 18 // 2


def test_optional_layers_are_skipped(world: dict[str, Any]) -> None:
    cells = build(world, recipe_dict([
        {"name": "gone", "source": "cover", "optional": True,
         "transform": {"type": "raster", "file": "missing.tif", "columns": {"g": 1}}},
        {"name": "uses_gone", "optional": True, "transform": {"type": "derived", "columns": {"h": "g * 2"}}},
    ]))
    assert "g" not in cells and "h" not in cells
    with pytest.raises(ValueError, match="no files"):
        build(world, recipe_dict([{"name": "gone", "source": "cover",
                                   "transform": {"type": "raster", "file": "missing.tif", "columns": {"g": 1}}}]))


def test_missing_mask_is_an_error_even_if_optional(world: dict[str, Any]) -> None:
    d = recipe_dict([])
    d["targets"]["earth"]["layers"][0].update(optional=True, transform={
        "type": "raster", "file": "missing.tif", "columns": {"temp": 1}})
    with pytest.raises(ValueError, match="no files"):
        build(world, d)


def test_script_result_shapes(world: dict[str, Any]) -> None:
    script(world, "as_dict", """
        OUTPUTS = ["d"]
        def transform(ctx):
            return {"d": ctx.cells["lat"].to_numpy() * 0 + 1}
    """)
    script(world, "as_frame", """
        import pandas as pd
        OUTPUTS = ["f"]
        def transform(ctx):
            ids = ctx.cell_ids[:5]
            return pd.DataFrame({"cell_id": ids, "f": range(5)})
    """)
    script(world, "as_points", """
        import pandas as pd
        OUTPUTS = ["n"]
        def transform(ctx):  # three points in one cell, one in another, summed
            return pd.DataFrame({"lat": [45.1, 45.2, 45.3, 5.0], "lon": [5.0, 5.1, 5.2, 5.0], "n": [1, 1, 1, 1]})
    """)
    script(world, "as_raster", """
        import rioxarray
        OUTPUTS = ["first", "second"]
        def transform(ctx):  # the 2-band file of this layer's source
            return rioxarray.open_rasterio(ctx.files[0], masked=True)
    """)
    script(world, "as_grid", """
        import numpy as np
        OUTPUTS = ["g"]
        def transform(ctx):
            return {"g": np.ones((ctx.grid.nrows, ctx.grid.ncols))}
    """)
    script(world, "distance", """
        OUTPUTS = ["dist_pole_km", "pole_prox"]
        def transform(ctx):
            return ctx.points_distance([90], [0], column="pole", ramp_km=(0, 10_000))
    """)
    cells = build(world, recipe_dict([
        {"name": "a", "transform": {"type": "script", "script": "as_dict"}},
        {"name": "b", "transform": {"type": "script", "script": "as_frame"}},
        {"name": "c", "transform": {"type": "script", "script": "as_points", "agg": "sum"}},
        {"name": "r", "source": "cover", "transform": {"type": "script", "script": "as_raster"}},
        {"name": "g", "transform": {"type": "script", "script": "as_grid"}},
        {"name": "p", "transform": {"type": "script", "script": "distance"}},
    ]))
    assert (cells.d == 1).all()
    assert cells.f.notna().sum() == 5
    assert sorted(cells.n.dropna().tolist()) == [1, 3]
    assert np.allclose(cells["first"], 10) and np.allclose(cells["second"], 5)
    assert (cells.g == 1).all()
    north = cells.loc[cells.lat.idxmax()]
    assert north.dist_pole_km == pytest.approx(5 * np.pi / 180 * 6371, rel=1e-6)


def test_script_must_return_its_outputs(world: dict[str, Any]) -> None:
    script(world, "liar", """
        OUTPUTS = ["promised"]
        def transform(ctx):
            return {"other": ctx.cells["lat"].to_numpy()}
    """)
    with pytest.raises(ValueError, match="missing \\['promised'\\]"):
        build(world, recipe_dict([{"name": "l", "transform": {"type": "script", "script": "liar"}}]))


def test_points_distance_builtin(world: dict[str, Any]) -> None:
    pts = world["raw"] / "pts" / "points.csv"
    pts.parent.mkdir()
    pd.DataFrame({"lat": [45.0, -45.0], "lon": [5.0, 5.0], "kind": ["shield", "strato"]}).to_csv(pts, index=False)
    d = recipe_dict([{"name": "v", "source": {"type": "local"},
                      "transform": {"type": "points_distance", "file": "points.csv", "column": "volc",
                                    "where": "kind == 'shield'"}}])
    (world["raw"] / "v").symlink_to(pts.parent)  # inline source -> folder named after the layer
    cells = build(world, d)
    hit = cells.loc[(cells.lat == 45) & (cells.lon == 5)]
    assert float(hit.dist_volc_km.iloc[0]) == pytest.approx(0, abs=1e-6)
    assert float(hit.volc_prox.iloc[0]) == 1


def test_resampling_other_resolution(world: dict[str, Any], tmp_path: Path) -> None:
    """A layer at a resolution that is not a multiple of the cell size is regridded too."""
    write_tif(world["raw"] / "odd" / "odd.tif", np.full((24, 48), 7.0), 7.5)
    d = recipe_dict([{"name": "odd", "source": {"type": "local"}, "resampling": "nearest",
                      "transform": {"type": "raster", "file": "odd.tif", "columns": {"odd": 1}}}])
    cells = build(world, d)
    assert np.allclose(cells.odd, 7)
