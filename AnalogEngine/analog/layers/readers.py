"""Readers turn a download's files into values with positions for the methods (methods.py). They know file formats and nothing about layers or grids. Every reader is called as read(dataset, body), takes its files from dataset.on_disk() or dataset.path, and gives positions in the body's standard coordinates (latitude north-positive, longitude east from -180 to 180).

What a reader returns:
    Field       measured values with positions, as one measurement or as ready-made statistics over time
    Dem         an elevation model, read a strip of rows at a time
    DataFrame   positions of things, with lat and lon columns
"""
import numpy as np
import pandas as pd
import rasterio
import xarray as xr
from typing import Callable
from dataclasses import dataclass
from rasterio.windows import Window
from pyproj import CRS, Transformer


@dataclass
class Field:
    lat: np.ndarray     # one per row with lon one per column (a lat/lon raster), or one per value
    lon: np.ndarray
    values: dict        # {"": values} for one measurement, or {statistic over time: values} when the source gives them ready-made, such as {"mean": ..., "max": ...}


@dataclass
class Dem:
    """A global elevation model with square pixels in degrees."""
    read_rows: Callable     # read_rows(top, bottom): elevation in metres of pixel rows top to bottom - 1, every column, NaN where there is no data
    row_lat: np.ndarray     # latitude of each pixel row, north first
    col_lon: np.ndarray     # longitude of each pixel column


def raster_band(path, band=1):
    """One band of a raster file as (values, lat, lon) with no-data as NaN: lat per row (north first) and lon per column for a lat/lon raster, one per pixel for a projected one. band is a number, or a word from the band's description such as "mean" (band 1 if none matches)."""
    with rasterio.open(path) as src:
        if isinstance(band, str):
            band = next((i for i, text in enumerate(src.descriptions, start=1) if text and band in text.lower()), 1)
        values = src.read(band, masked=True).astype("float64").filled(np.nan)
        x = src.transform.c + src.transform.a * (np.arange(src.width) + 0.5)
        y = src.transform.f + src.transform.e * (np.arange(src.height) + 0.5)
        if src.crs.is_geographic:
            return (values, y, x) if y[0] > y[-1] else (values[::-1], y[::-1], x)
        crs = CRS.from_wkt(src.crs.to_wkt())
        lon, lat = Transformer.from_crs(crs, crs.geodetic_crs, always_xy=True).transform(*np.meshgrid(x, y))
        return values, lat, lon


# ----------------------------------------------------------------------------- measured values

def worldclim_bio(**numbers):
    """Reader for WorldClim bioclimatic variables, given as statistic over time = BIO number: mean=1 reads BIO1, the annual mean temperature."""
    def read(dataset, body):
        bands = {time: raster_band(dataset.path / f"wc2.1_10m_bio_{number}.tif") for time, number in numbers.items()}
        _, lat, lon = next(iter(bands.values()))
        return Field(lat=lat, lon=body.coordinates.east_lon(lon), values={time: values for time, (values, _, _) in bands.items()})
    return read


def worldclim_land(dataset, body):
    """Share of land (%): WorldClim has values on land and none at sea."""
    values, lat, lon = raster_band(dataset.path / "wc2.1_10m_bio_1.tif")
    return Field(lat=lat, lon=body.coordinates.east_lon(lon), values={"": np.where(np.isnan(values), 0.0, 100.0)})


def modis_land_cover(*classes):
    """Reader for the summed percent cover of MODIS MCD12C1 IGBP classes. Class c is band c + 1 of Land_Cover_Type_1_Percent, a 0.05 degree global grid with row 0 at the north pole."""
    def read(dataset, body):
        path = dataset.on_disk()[0]
        try:
            with rasterio.open(path) as src:
                layer = next(name for name in src.subdatasets if name.endswith("Land_Cover_Type_1_Percent"))
            with rasterio.open(layer) as src:
                bands = [src.read(c + 1) for c in classes]
        except rasterio.errors.RasterioIOError:             # pip builds of GDAL have no HDF4 driver (conda's libgdal-hdf4 does), so read with pyhdf
            from pyhdf.SD import SD
            every_class = SD(str(path)).select("Land_Cover_Type_1_Percent").get()       # reading all classes at once takes seconds, slicing one class out of the file about a minute
            bands = [every_class[:, :, c] for c in classes]
        values = sum(np.where(band == 255, np.nan, band.astype("float64")) for band in bands)     # 255 = no data
        step = 180 / values.shape[0]
        return Field(lat=90 - step * (np.arange(values.shape[0]) + 0.5), lon=-180 + step * (np.arange(values.shape[1]) + 0.5), values={"": values})
    return read


def gedi_biomass(dataset, body):
    """GEDI aboveground biomass density (Mg/ha), the band described as the mean."""
    values, lat, lon = raster_band(dataset.on_disk()[0], band="mean")
    return Field(lat=lat, lon=body.coordinates.east_lon(lon), values={"": values})


# ----------------------------------------------------------------------------- elevation models

def etopo_tiles(dataset, body):
    """ETOPO 2022 surface elevation: 15 arc-second tiles of 15 by 15 degrees (12 rows of 24), stitched as they are read."""
    tiles = {}
    for path in dataset.on_disk():
        src = rasterio.open(path)
        tiles[round((90 - src.bounds.top) / 15), round((src.bounds.left + 180) / 15) % 24] = src
    size = next(iter(tiles.values())).height

    def read_rows(top, bottom):
        out = np.empty((bottom - top, 24 * size))
        for tile_row in range(top // size, (bottom - 1) // size + 1):
            start, stop = max(top, tile_row * size), min(bottom, (tile_row + 1) * size)
            for tile_col in range(24):
                window = Window(0, start - tile_row * size, size, stop - start)
                out[start - top:stop - top, tile_col * size:(tile_col + 1) * size] = tiles[tile_row, tile_col].read(1, window=window, masked=True).astype("float64").filled(np.nan)
        return out

    pixel_deg = 15 / size
    return Dem(read_rows=read_rows, row_lat=90 - pixel_deg * (np.arange(12 * size) + 0.5), col_lon=body.coordinates.east_lon(-180 + pixel_deg * (np.arange(24 * size) + 0.5)))


def lola_grid(dataset, body):
    """LOLA LDEM64 in km, gridline-registered: pixel centers on whole multiples of 1/64 degree from 0 to 360 east, so the last column repeats the first and is dropped."""
    moon = xr.open_dataset(dataset.on_disk()[0])
    if moon.lat[0] < moon.lat[-1]:
        moon = moon.isel(lat=slice(None, None, -1))
    moon = moon.isel(lon=slice(0, -1))

    def read_rows(top, bottom):
        return moon.z.isel(lat=slice(top, bottom)).values.astype("float64") * 1000

    return Dem(read_rows=read_rows, row_lat=moon.lat.values, col_lon=body.coordinates.east_lon(moon.lon.values))


def mola_mosaic(dataset, body):
    """MOLA 463 m mosaic: equirectangular, 180 west to 180 east."""
    src = rasterio.open(dataset.on_disk()[0])

    def read_rows(top, bottom):
        return src.read(1, window=Window(0, top, src.width, bottom - top), masked=True).astype("float64").filled(np.nan)

    pixel_deg = 360 / src.width
    return Dem(read_rows=read_rows, row_lat=90 - pixel_deg * (np.arange(src.height) + 0.5), col_lon=body.coordinates.east_lon(-180 + pixel_deg * (np.arange(src.width) + 0.5)))


# ----------------------------------------------------------------------------- positions of things

BASALTIC_TYPES = r"shield|volcanic field|fissure|lava cone|lava field|pyroclastic cone"


def holocene_volcanoes(basaltic=False):
    """Reader for Smithsonian GVP Holocene volcanoes. basaltic keeps only types that are mostly effusive basalt (shields, volcanic fields, fissure vents, lava cones): the file has no rock type, so the volcano type stands in for it."""
    def read(dataset, body):
        volcanoes = pd.read_csv(dataset.on_disk()[0]).rename(columns={"LatitudeDecimal": "lat", "LongitudeDecimal": "lon"}).dropna(subset=["lat", "lon"])
        if basaltic:
            volcanoes = volcanoes[volcanoes.VolcanoType.str.contains(BASALTIC_TYPES, case=False, na=False)]
        return volcanoes.assign(lon=body.coordinates.east_lon(volcanoes.lon))
    return read


def wikidata_points(dataset, body):
    """Points from a Wikidata query (item, lat, lon). An item listed with several coordinates is kept once."""
    points = pd.read_csv(dataset.on_disk()[0]).dropna(subset=["lat", "lon"]).drop_duplicates("item")
    return points.assign(lon=body.coordinates.east_lon(points.lon))


def robbins_mars_craters(dataset, body):
    """Robbins and Hynek 2012 Mars craters as saved by the download (craterid, lat, lon_e from 0 to 360 east, diamkm)."""
    craters = pd.read_csv(dataset.on_disk()[0])
    return pd.DataFrame({"lat": craters.lat, "lon": body.coordinates.east_lon(craters.lon_e), "diameter_km": craters.diamkm})


def lroc_pits(dataset, body):
    """LROC Lunar Pit Atlas table as saved by the download (Lat., Long. and the pits' sizes)."""
    pits = pd.read_csv(dataset.on_disk()[0]).rename(columns={"Lat.": "lat", "Long.": "lon"}).dropna(subset=["lat", "lon"])
    return pits.assign(lon=body.coordinates.east_lon(pits.lon))
