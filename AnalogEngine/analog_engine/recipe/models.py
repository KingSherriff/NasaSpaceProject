"""The recipe: the user's description of what goes into the data. Plain data (YAML or JSON).

A recipe lists targets (earth, moon, mars, ...). Each target has a cell size and a list of layers;
each layer is a source (where the files come from) and a transform (how the files become columns
on the target's grid). The models here are the one definition of that format: the engine reads
them, `check` validates them, and `Recipe.model_json_schema()` is the schema for the frontend panel.

Everything a user can type in a recipe is data: expressions are parsed by recipe.expr (never
eval'd) and scripts are picked by name from a server-side folder, never uploaded.
"""

from __future__ import annotations

import json
import math
from pathlib import Path
from typing import Annotated, Any, Literal

import yaml
from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from .expr import parse

Name = Annotated[str, Field(pattern=r"^[a-z][a-z0-9_]*$", max_length=64)]
"""Lower-case identifier: targets, layers, sources, scripts."""
Column = Annotated[str, Field(pattern=r"^[A-Za-z_][A-Za-z0-9_]*$", max_length=64)]
"""A column of the cells table."""
Resampling = Literal["average", "nearest", "bilinear", "cubic", "mode", "min", "max", "med", "sum"]
"""rasterio resampling used when a layer's raster is regridded onto the target grid."""


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


# ----------------------------------------------------------------------------- sources
class HttpSource(Strict):
    """One file over HTTP(S). unzip = extract a .zip next to it."""

    type: Literal["http"] = "http"
    url: str
    filename: str | None = None
    unzip: bool = False


class HttpListingSource(Strict):
    """Every file on a directory listing page whose name matches `pattern` (regex)."""

    type: Literal["http_listing"] = "http_listing"
    url: str
    pattern: str


class EarthaccessSource(Strict):
    """NASA Earthdata granules (login via earthaccess, ~/.netrc).

    granule_pattern  regex the granule name must match
    prefer           regex: granules matching it are taken first
    count            how many granules to download
    """

    type: Literal["earthaccess"] = "earthaccess"
    short_name: str | None = None
    version: str | None = None
    concept_id: str | None = None
    temporal: tuple[str, str] | None = None
    granule_pattern: str | None = None
    prefer: str | None = None
    count: int = Field(1, ge=1)

    @model_validator(mode="after")
    def _collection(self) -> EarthaccessSource:
        if not (self.short_name or self.concept_id):
            raise ValueError("give short_name or concept_id")
        return self


class WfsSource(Strict):
    """An OGC WFS feature layer saved as CSV. layer = exact name, or layer_contains = words in it."""

    type: Literal["wfs"] = "wfs"
    url: str
    layer: str | None = None
    layer_contains: list[str] = Field(default_factory=list)
    filename: str = "features.csv"

    @model_validator(mode="after")
    def _layer(self) -> WfsSource:
        if not (self.layer or self.layer_contains):
            raise ValueError("give layer or layer_contains")
        return self


class SparqlSource(Strict):
    """A SPARQL query saved as CSV."""

    type: Literal["sparql"] = "sparql"
    endpoint: str
    query: str
    filename: str = "query.csv"


class LocalSource(Strict):
    """Files already in the source folder (data/raw/<source>/); nothing is downloaded."""

    type: Literal["local"] = "local"


Source = Annotated[
    HttpSource | HttpListingSource | EarthaccessSource | WfsSource | SparqlSource | LocalSource,
    Field(discriminator="type"),
]


# ----------------------------------------------------------------------------- transforms
class RasterTransform(Strict):
    """A raster file regridded onto the target grid.

    file        glob inside the source folder; `pick` chooses when several files match
    columns     {column: band} or {column: [bands]}; several bands are summed. 1-based, as in GDAL
    subdataset  name suffix of an HDF / NetCDF subdataset
    nodata      extra fill value to mask (on top of the file's own nodata)
    """

    type: Literal["raster"] = "raster"
    file: str
    pick: Literal["first", "last"] = "first"
    columns: dict[Column, int | list[int]] = Field(min_length=1)
    subdataset: str | None = None
    nodata: float | None = None


class TerrainTransform(Strict):
    """DEM tiles -> slope, roughness and elevation statistics per cell (see layers/terrain.py)."""

    type: Literal["terrain"] = "terrain"
    files: str
    n_jobs: int = Field(4, ge=1)


class DerivedTransform(Strict):
    """Columns computed from columns already in the table: {column: expression}.

    Later entries may use earlier ones. Expression syntax: recipe/expr.py.
    """

    type: Literal["derived"] = "derived"
    columns: dict[Column, str] = Field(min_length=1)

    @field_validator("columns")
    @classmethod
    def _parse(cls, columns: dict[str, str]) -> dict[str, str]:
        for col, src in columns.items():
            try:
                parse(src)
            except ValueError as e:
                raise ValueError(f"{col}: {e}") from e
        return columns


class PointsTransform(Strict):
    """Distance to the nearest point of a CSV table: adds dist_<column>_km and <column>_prox.

    where    expression over the point table: only matching points count
    ramp_km  (full, zero): proximity is 1 up to `full` km, linear down to 0 at `zero` km
    """

    type: Literal["points_distance"] = "points_distance"
    file: str
    lat_col: Column = "lat"
    lon_col: Column = "lon"
    column: Column
    where: str | None = None
    ramp_km: tuple[float, float] = (25, 100)

    @field_validator("where")
    @classmethod
    def _parse(cls, where: str | None) -> str | None:
        if where is not None:
            parse(where)
        return where


class ScriptTransform(Strict):
    """A user script from the transforms folder, picked by name (see layers/script.py).

    agg  how a returned point table (lat, lon, values) is reduced to one value per cell
    """

    type: Literal["script"] = "script"
    script: Name
    params: dict[str, Any] = Field(default_factory=dict)
    agg: Literal["mean", "sum", "min", "max", "median", "first"] = "mean"


Transform = Annotated[
    RasterTransform | TerrainTransform | DerivedTransform | PointsTransform | ScriptTransform,
    Field(discriminator="type"),
]
FILE_TRANSFORMS: tuple[type, ...] = (RasterTransform, TerrainTransform, PointsTransform)
"""Transforms that read files, so their layer needs a source."""


# ----------------------------------------------------------------------------- layer / target / recipe
class Layer(Strict):
    """One source -> one or more columns of the target's cells table.

    source       name of an entry in recipe.sources, or an inline source (its folder is the layer
                 name). None for layers that only use columns already in the table.
    cite         URL / citation shown in the sources table
    percentiles  add <col>_p (percentile over the target's cells) for every output, or for these
    overwrite    allow replacing columns that already exist (e.g. a gap fill)
    optional     skip the layer (and the layers that need its columns) when its files are missing
    resampling   used when the layer's raster is not an exact multiple of the target grid
    """

    name: Name
    description: str = ""
    cite: str = ""
    source: Name | Source | None = None
    transform: Transform
    percentiles: bool | list[Column] = False
    overwrite: bool = False
    optional: bool = False
    resampling: Resampling = "average"

    @model_validator(mode="after")
    def _needs_source(self) -> Layer:
        if isinstance(self.transform, FILE_TRANSFORMS) and self.source is None:
            raise ValueError(f"a {self.transform.type} transform reads files, so the layer needs a source")
        return self


class Target(Strict):
    """One body's table: cells of cell_deg (or ~cell_km) on a global lat/lon grid.

    mask  the layer that decides which cells exist (rows where all its columns are defined);
          None = every cell of the grid
    """

    description: str = ""
    radius_km: float = Field(gt=0)
    cell_deg: float | None = Field(None, gt=0, le=180)
    cell_km: float | None = Field(None, gt=0)
    mask: Name | None = None
    layers: list[Layer] = Field(default_factory=list)

    @model_validator(mode="after")
    def _grid(self) -> Target:
        if (self.cell_deg is None) == (self.cell_km is None):
            raise ValueError("give exactly one of cell_deg and cell_km")
        if self.cell_deg is not None:
            n = 180 / self.cell_deg
            if not math.isclose(n, round(n), rel_tol=0, abs_tol=1e-9):
                raise ValueError(f"cell_deg {self.cell_deg} must divide 180°")
        names = [l.name for l in self.layers]
        dupes = sorted({n for n in names if names.count(n) > 1})
        if dupes:
            raise ValueError(f"duplicate layer names {dupes}")
        if self.mask is not None and self.mask not in names:
            raise ValueError(f"mask {self.mask!r} is not one of the layers")
        return self

    @property
    def grid_deg(self) -> float:
        """The cell size in degrees; cell_km is converted on the sphere and snapped to divide 180°."""
        if self.cell_deg is not None:
            return 180 / round(180 / self.cell_deg)
        assert self.cell_km is not None
        deg = self.cell_km / (math.pi * self.radius_km / 180)
        return 180 / max(1, round(180 / deg))


class Recipe(Strict):
    """Everything that goes into one dataset."""

    version: Literal[1] = 1
    name: Name
    description: str = ""
    sources: dict[Name, Source] = Field(default_factory=dict)
    targets: dict[Name, Target] = Field(min_length=1)

    @model_validator(mode="after")
    def _source_refs(self) -> Recipe:
        missing = sorted({
            f"{t}.{l.name} -> {l.source}"
            for t, target in self.targets.items() for l in target.layers
            if isinstance(l.source, str) and l.source not in self.sources
        })
        if missing:
            raise ValueError(f"layers use sources that are not in `sources`: {missing}")
        return self

    def source_of(self, layer: Layer) -> tuple[str, Source] | None:
        """(folder name under data/raw, source spec) of a layer, or None."""
        if layer.source is None:
            return None
        if isinstance(layer.source, str):
            return layer.source, self.sources[layer.source]
        return layer.name, layer.source


# ----------------------------------------------------------------------------- files
def load_recipe(path: str | Path) -> Recipe:
    """A recipe from a .yaml / .yml / .json file."""
    return Recipe.model_validate(read_recipe_data(path))


def read_recipe_data(path: str | Path) -> Any:
    """The raw (not yet validated) recipe data of a file."""
    path = Path(path)
    text = path.read_text()
    return json.loads(text) if path.suffix == ".json" else yaml.safe_load(text)


def schema() -> dict[str, Any]:
    """JSON Schema of the recipe format (for the frontend panel)."""
    return Recipe.model_json_schema()
