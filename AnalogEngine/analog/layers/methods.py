"""How values become statistics per cell of a body's grid. Methods know grids and nothing about files or layers: readers (readers.py) hand them values with positions.

    field_stats   measured values (a Field) → statistics of the values in each cell, for each statistic over time the data has
    raster_stats  a raster read a strip at a time (a Raster) → the same statistics, a row of cells at a time
    point_stats   positions of things → km from each cell's center to the nearest one, and how many are in each cell
    terrain       an elevation model (a Dem) → statistics of elevation, slope and roughness in each cell, worked out at full resolution
"""
import numpy as np
import pandas as pd
from scipy import ndimage
from sklearn.neighbors import BallTree


DERIVED = {"range": ("max", "min"), "relief": ("p95", "p05"), "hypsometry": ("mean", "min", "max")}     # statistics worked out from other statistics
TERRAIN_STATS = ("mean", "min", "max", "p05", "p10", "p50", "p90", "p95")                              # computed for elevation, slope and roughness in one pass over the model


def base(stats):
    """The statistics that have to be computed from the values to give stats, in order."""
    out = []
    for stat in stats:
        for needed in DERIVED.get(stat, (stat,)):
            if needed not in out:
                out.append(needed)
    return out


def finish(table, stats):
    """The table with the derived statistics in stats added, and only stats kept, in their order."""
    table = table.copy()
    if "range" in stats:
        table["range"] = table["max"] - table["min"]
    if "relief" in stats:
        table["relief"] = table["p95"] - table["p05"]                                       # relief without the most extreme values
    if "hypsometry" in stats:
        table["hypsometry"] = (table["mean"] - table["min"]) / (table["max"] - table["min"])  # 0 = plain with a few peaks, 1 = plateau with a few pits, NaN where flat
    return table[list(stats)]


# ----------------------------------------------------------------------------- measured values

def pixel_rows(grid, row_lat):
    """For each row of cells, the raster rows whose centers fall in it, as (row, first, end) for a raster with rows north first. Rows of cells without a raster row are skipped."""
    rows = grid.row(row_lat)
    firsts = np.searchsorted(rows, np.arange(grid.nrows))
    ends = np.searchsorted(rows, np.arange(grid.nrows), side="right")
    return [(row, first, end) for row, (first, end) in enumerate(zip(firsts, ends)) if end > first]


def summarize(grid, values, lat, lon, stats):
    """Statistics per cell of the values whose positions fall in it (see Pixels.summarize).

    For a lat/lon raster, lat and lon are one per row (north first) and one per column, and the raster is worked a row of cells at a time. Otherwise they give the position of every value: a projected raster or a list of points. A lat/lon raster with pixels larger than the cells is spread instead (see spread), since most cells would hold no pixel center.
    """
    if np.ndim(values) == 2 and np.ndim(lat) == 1:
        if max(spacing(lat), spacing(lon)) > grid.cell_deg:
            return spread(grid, values, lat, lon, stats)
        return pd.concat([Pixels(grid, lat[first:end, None], lon[None, :]).summarize(values[first:end], stats) for _, first, end in pixel_rows(grid, lat)])
    return Pixels(grid, lat, lon).summarize(values, stats)


def spacing(positions):
    """Degrees between the neighbouring rows or columns of a lat/lon raster."""
    return float(np.median(np.abs(np.diff(positions))))


def spread(grid, values, lat, lon, stats):
    """A lat/lon raster with pixels larger than the cells: every cell gets the value of the pixel its center falls in, unchanged, as each of stats (one value has no spread within a cell). NaN where the center is in no pixel."""
    cell_lat, cell_lon = grid.centers(np.arange(0, grid.size, grid.ncols))[0], grid.centers(np.arange(grid.ncols))[1]
    lat_gap, lon_gap = np.abs(cell_lat[:, None] - lat[None, :]), np.abs((cell_lon[:, None] - lon[None, :] + 180) % 360 - 180)
    found = np.asarray(values, dtype="float64")[lat_gap.argmin(axis=1)][:, lon_gap.argmin(axis=1)]
    found[lat_gap.min(axis=1) > spacing(lat) * 0.5001] = np.nan
    found[:, lon_gap.min(axis=1) > spacing(lon) * 0.5001] = np.nan
    return pd.DataFrame({stat: found.ravel() for stat in stats}, index=pd.Index(np.arange(grid.size), name="cell_id"))


class Pixels:
    """Values at known positions (raster pixels or points) sorted into the cells of a grid. Worked out once, so several arrays at the same positions can be summarized cheaply."""

    def __init__(self, grid, lat, lon):
        """lat and lon have the shape of the values or broadcast to it, like lat[:, None] and lon[None, :] for a lat/lon raster."""
        ids = np.ravel(grid.cell_id(lat, lon))
        self.order = np.argsort(ids, kind="stable").astype(np.int32)
        self.cells, first, count = np.unique(ids[self.order], return_index=True, return_counts=True)
        self.row = np.repeat(np.arange(len(self.cells), dtype=np.int32), count)
        self.place = np.arange(len(ids), dtype=np.int32) - np.repeat(first, count).astype(np.int32)
        self.width = count.max()

    def summarize(self, values, stats):
        """Statistics per cell of values (one per position), leaving out NaN, as a table indexed by cell_id with one column per statistic: "mean", "min", "max" or a percentile such as "p90" (interpolated like np.percentile). NaN where a cell has no valid value."""
        table = np.full((len(self.cells), self.width), np.nan)
        table[self.row, self.place] = np.asarray(values, dtype="float64").ravel()[self.order]
        if any(stat != "mean" for stat in stats):
            table.sort(axis=1)                              # NaN sorts to the end of each row
        valid = (~np.isnan(table)).sum(axis=1)
        last = np.maximum(valid - 1, 0)
        rows = np.arange(len(table))
        out = {}
        for stat in stats:
            if stat == "mean":
                with np.errstate(invalid="ignore"):
                    out[stat] = np.nansum(table, axis=1) / valid
            elif stat == "min":
                out[stat] = table[:, 0]
            elif stat == "max":
                out[stat] = table[rows, last]
            else:
                position = last * float(stat[1:]) / 100
                low, high = np.floor(position).astype(int), np.ceil(position).astype(int)
                out[stat] = table[rows, low] + (position - low) * (table[rows, high] - table[rows, low])
        return pd.DataFrame(out, index=pd.Index(self.cells, name="cell_id"))


def field_stats(field, body, stats):
    """Statistics per cell of measured values. Data with statistics over time gets columns <time statistic>_<statistic> for each of them."""
    tables = []
    for time, values in field.values.items():
        table = finish(summarize(body.grid, values, field.lat, field.lon, base(stats)), stats)
        tables.append(table.add_prefix(f"{time}_") if time else table)
    return pd.concat(tables, axis=1)


def raster_stats(raster, body, stats):
    """Statistics per cell of a raster that is read a strip of rows at a time: each row of cells from the pixel rows whose centers fall in it. A raster with pixels larger than the cells is small, so it is read whole and spread (see spread)."""
    grid = body.grid
    if max(spacing(raster.row_lat), spacing(raster.col_lon)) > grid.cell_deg:
        return finish(summarize(grid, raster.read_rows(0, len(raster.row_lat)), raster.row_lat, raster.col_lon, base(stats)), stats)
    rows = []
    for row, first, end in pixel_rows(grid, raster.row_lat):
        rows.append(Pixels(grid, raster.row_lat[first:end, None], raster.col_lon[None, :]).summarize(raster.read_rows(first, end), base(stats)))
        print(f"  {row + 1} of {grid.nrows} rows of cells", end="\r")
    return finish(pd.concat(rows), stats)


# ----------------------------------------------------------------------------- positions of things

def point_stats(points, body, stats):
    """km from every cell's center to the nearest point, on the body's mean sphere, and the number of points in each cell. points is a table with lat and lon columns."""
    grid, ids = body.grid, np.arange(body.grid.size)
    out = pd.DataFrame(index=pd.Index(ids, name="cell_id"))
    if "distance" in stats:
        tree = BallTree(np.radians(points[["lat", "lon"]].to_numpy(dtype=float)), metric="haversine")
        distance, _ = tree.query(np.radians(np.column_stack(grid.centers(ids))), k=1)
        out["distance"] = distance[:, 0] * body.shape.mean_km
    if "count" in stats:
        out["count"] = np.bincount(grid.cell_id(points.lat.to_numpy(), points.lon.to_numpy()), minlength=grid.size)
    return out[list(stats)]


# ----------------------------------------------------------------------------- elevation models

SOBEL_X = np.array([[-1, 0, 1], [-2, 0, 2], [-1, 0, 1]]) / 8
SOBEL_Y = np.array([[1, 2, 1], [0, 0, 0], [-1, -2, -1]]) / 8


def slope_and_roughness(elevation, row_lat, radius_m):
    """Slope in degrees (Sobel gradient) and terrain ruggedness index in metres (mean absolute difference to the 8 neighbours) of every pixel of a strip of a global model. Longitude wraps around the globe."""
    height, width = elevation.shape
    pixel_m = np.radians(360 / width) * radius_m
    pixel_x_m = (pixel_m * np.cos(np.radians(row_lat)))[:, None]
    pixel_x_m[pixel_x_m < 1] = np.nan                       # the pole itself has no east-west direction

    filled = np.pad(np.where(np.isnan(elevation), np.nanmean(elevation), elevation), ((0, 0), (1, 1)), mode="wrap")
    dzdx = ndimage.convolve(filled, SOBEL_X, mode="nearest")[:, 1:-1] / pixel_x_m
    dzdy = ndimage.convolve(filled, SOBEL_Y, mode="nearest")[:, 1:-1] / pixel_m
    slope = np.degrees(np.arctan(np.hypot(dzdx, dzdy)))
    slope[np.isnan(elevation)] = np.nan

    padded = np.pad(np.pad(elevation, ((1, 1), (0, 0)), constant_values=np.nan), ((0, 0), (1, 1)), mode="wrap")
    total, count = np.zeros_like(elevation), np.zeros_like(elevation)
    for dy, dx in [(-1, -1), (-1, 0), (-1, 1), (0, -1), (0, 1), (1, -1), (1, 0), (1, 1)]:
        difference = np.abs(elevation - padded[1 + dy:1 + dy + height, 1 + dx:1 + dx + width])
        valid = ~np.isnan(difference)
        total += np.where(valid, difference, 0)
        count += valid
    with np.errstate(invalid="ignore"):
        return slope, total / np.where(count > 0, count, np.nan)


def terrain(dem, body):
    """TERRAIN_STATS of elevation, slope and roughness in every cell, worked out from the full-resolution model a row of cells at a time: {"elevation": table, "slope": table, "roughness": table}."""
    grid, radius_m = body.grid, body.shape.mean_km * 1000
    tables = {"elevation": [], "slope": [], "roughness": []}
    for row, first, end in pixel_rows(grid, dem.row_lat):
        top, bottom = max(first - 1, 0), min(end + 1, len(dem.row_lat))     # one extra pixel row each side, so edge pixels see their neighbours
        elevation = dem.read_rows(top, bottom)
        slope, roughness = slope_and_roughness(elevation, dem.row_lat[top:bottom], radius_m)
        keep = slice(first - top, end - top)
        pixels = Pixels(grid, dem.row_lat[first:end, None], dem.col_lon[None, :])
        for name, values in [("elevation", elevation), ("slope", slope), ("roughness", roughness)]:
            tables[name].append(pixels.summarize(values[keep], TERRAIN_STATS))
        print(f"  {row + 1} of {grid.nrows} rows of cells", end="\r")
    return {name: pd.concat(rows) for name, rows in tables.items()}
