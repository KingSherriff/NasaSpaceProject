"""Readers turn a download's files into values with positions for the methods (methods.py). They know file formats and nothing about layers or grids. Every reader is called as read(dataset, body), takes its files from dataset.on_disk() or dataset.path, and gives positions in the body's standard coordinates (latitude north-positive, longitude east from -180 to 180).

What a reader returns:
    Field       measured values with positions, as one measurement or as ready-made statistics over time
    Dem         an elevation model, read a strip of rows at a time
    Raster      any other raster too large to hold at once, read the same way
    DataFrame   positions of things, with lat and lon columns
"""
import re
import numpy as np
import pandas as pd
import pyogrio
import shapely
import rasterio
import xarray as xr
from typing import Callable
from dataclasses import dataclass
from rasterio.vrt import WarpedVRT
from rasterio.enums import Resampling
from rasterio.windows import Window
from rasterio.features import rasterize
from rasterio.transform import from_origin
from rasterio.warp import calculate_default_transform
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


@dataclass
class Raster:
    """A raster with rows of latitude and columns of longitude that is read a strip of rows at a time, as files of a square km a pixel do not fit in memory at once."""
    read_rows: Callable     # read_rows(top, bottom): values of pixel rows top to bottom - 1, every column, NaN where there is no data
    row_lat: np.ndarray     # latitude of each pixel row, north first
    col_lon: np.ndarray     # longitude of each pixel column


def rows_are_latitudes(crs):
    """Whether a map in this projection has rows of one latitude and columns of one longitude: plain degrees, or a cylindrical projection the right way up."""
    return crs.is_geographic or "cylindrical" in crs.coordinate_operation.method_name.lower() and "transverse" not in crs.coordinate_operation.method_name.lower()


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


def hdf4_layer(path, name):
    """One layer of an HDF4 file by name, as stored (no scale applied)."""
    try:
        with rasterio.open(path) as src:
            layer = next(sub for sub in src.subdatasets if sub.endswith(":" + name))
        with rasterio.open(layer) as src:
            return src.read(1)
    except rasterio.errors.RasterioIOError:                 # pip builds of GDAL have no HDF4 driver (conda's libgdal-hdf4 does), so read with pyhdf
        from pyhdf.SD import SD
        return SD(str(path)).select(name).get()


def over_time(maps):
    """Statistics over time of maps of the same shape, taken one at a time: for every pixel the mean, max, min and range (max - min) of the maps that have a value there, NaN where none has."""
    total = count = high = low = None
    for values in maps:
        if total is None:
            total, count, high, low = np.zeros(values.shape), np.zeros(values.shape, dtype=int), np.full(values.shape, -np.inf), np.full(values.shape, np.inf)
        valid = ~np.isnan(values)
        np.add(total, values, out=total, where=valid), np.add(count, valid, out=count), np.fmax(high, values, out=high), np.fmin(low, values, out=low)      # in place: these maps can be 200 MB each
    seen = count > 0
    return {"mean": total / np.where(seen, count, np.nan), "max": np.where(seen, high, np.nan), "min": np.where(seen, low, np.nan), "range": np.where(seen, high - low, np.nan)}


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


def modis_lst(dataset, body):
    """MODIS MOD11C3 land surface temperature in degrees C: statistics over time of every month's day map and night map (LST_Day_CMG and LST_Night_CMG, Terra's passes at about 10:30 and 22:30 local time). A 0.05 degree global grid with row 0 at the north pole, stored as kelvin / 0.02 with 0 for no data."""
    def maps():
        for path in dataset.on_disk():
            for name in ("LST_Day_CMG", "LST_Night_CMG"):
                stored = hdf4_layer(path, name)
                yield np.where(stored == 0, np.nan, stored * 0.02 - 273.15)
    values = over_time(maps())
    rows, cols = values["mean"].shape
    return Field(lat=90 - 180 / rows * (np.arange(rows) + 0.5), lon=-180 + 360 / cols * (np.arange(cols) + 0.5), values=values)


def diviner_temperature(dataset, body):
    """Diviner bolometric brightness temperature of the Moon's surface in degrees C (Williams et al. 2017): statistics over the lunar day of the 96 local-time bins (every 15 minutes) that were observed, in bins of 0.5 degrees, from all nadir observations of 2009 to 2015. One table per 10 degrees of latitude with columns clon, clat, ltim (hours), seven channels and tbol (kelvin); -9999 where a bin was never observed."""
    cube = np.full((360, 720, 96), np.nan, dtype="float32")
    for path in dataset.on_disk():
        table = pd.read_csv(path, skiprows=1, header=None, usecols=[0, 1, 2, 10], names=["lon", "lat", "hour", "kelvin"], skipinitialspace=True)
        cube[((90 - table.lat) // 0.5).astype(int), ((table.lon + 180) // 0.5).astype(int), (table.hour // 0.25).astype(int)] = np.where(table.kelvin == -9999, np.nan, table.kelvin - 273.15)
    return Field(lat=90 - 0.5 * (np.arange(360) + 0.5), lon=-180 + 0.5 * (np.arange(720) + 0.5), values=over_time(cube[:, :, hour] for hour in range(96)))


def reanalysis_maps(dataset, body, files, value, time="time", lat="lat", lon="lon"):
    """Statistics over time of the maps in netCDF files such as a Mars reanalysis: value(data) gives the map of every time step of one file, with dimensions named time, lat and lon unless said otherwise. files keeps only the files whose names contain it."""
    paths = [path for path in dataset.on_disk() if path.suffix == ".nc" and files in path.name]

    def maps():
        for path in paths:
            with xr.open_dataset(path, decode_times=False) as data:
                yield from value(data).sortby(lat, ascending=False).transpose(time, lat, lon).values

    with xr.open_dataset(paths[0], decode_times=False) as data:
        return Field(lat=np.sort(data[lat].values)[::-1], lon=body.coordinates.east_lon(data[lon].values), values=over_time(maps()))


def nearest_ground(data, variable, level):
    """A variable of a reanalysis file at the level nearest the ground (the largest sigma or pressure, a few metres up); as it is when level is empty."""
    return data[variable].isel({level: int(np.argmax(data[level].values))}) if level else data[variable]


def reanalysis(variable, level="", files="", offset=-273.15):
    """Reader for a variable of a Mars reanalysis: statistics over time of its maps. The default offset turns a temperature from kelvin into degrees C; 0 keeps a variable as stored. level names the vertical dimension of a variable in the air, which is taken at the level nearest the ground."""
    return lambda dataset, body: reanalysis_maps(dataset, body, files, lambda data: nearest_ground(data, variable, level) + offset)


def reanalysis_wind(east="u", north="v", level="lev", files=""):
    """Reader for the wind speed of a Mars reanalysis in m/s, from its eastward and northward winds at the level nearest the ground: statistics over time."""
    return lambda dataset, body: reanalysis_maps(dataset, body, files, lambda data: np.hypot(nearest_ground(data, east, level), nearest_ground(data, north, level)))


def dust_scenario(variable="cdodtot"):
    """Reader for the Mars dust climatology of Montabone et al. (the dustscenario files, one map per sol): statistics over the year of the column dust optical depth, in infrared absorption at 9.3 micron. cdodtot is the whole column above the ground, cdod610 the same normalized to a pressure of 610 Pa, which takes the terrain out."""
    return lambda dataset, body: reanalysis_maps(dataset, body, "dustscenario", lambda data: data[variable], time="Time", lat="latitude", lon="longitude")


def worldclim_monthly(name):
    """Reader for a WorldClim monthly variable (wind, srad, vapr): statistics over time of its twelve monthly means."""
    def read(dataset, body):
        months = [raster_band(dataset.path / f"wc2.1_10m_{name}_{month:02d}.tif") for month in range(1, 13)]
        _, lat, lon = months[0]
        return Field(lat=lat, lon=body.coordinates.east_lon(lon), values=over_time(values for values, _, _ in months))
    return read


def modis_cmg(*layers, fill, scale):
    """Reader for layers of a MODIS global grid product (HDF4, rows from the north pole, columns from 180 west): statistics over time of every file's map of each of layers, stored as value / scale with fill for no data."""
    def read(dataset, body):
        def maps():
            for path in dataset.on_disk():
                for name in layers:
                    stored = hdf4_layer(path, name)
                    yield np.where(stored == fill, np.nan, stored * scale)
        values = over_time(maps())
        rows, cols = values["mean"].shape
        return Field(lat=90 - 180 / rows * (np.arange(rows) + 0.5), lon=-180 + 360 / cols * (np.arange(cols) + 0.5), values=values)
    return read


def odyssey_element(name):
    """Reader for a Mars Odyssey gamma ray spectrometer element map (the smoothed tables of 5 degree bins, h2o for water): rows of bin center latitude, longitude from 0 to 360 east, concentration and its sigma; 9999.999 where there is none (the poles, where the method does not apply)."""
    def read(dataset, body):
        table = pd.read_csv(dataset.path / f"{name}_sr_5x5.tab", sep=r"\s+", header=None, usecols=[0, 1, 2], names=["lat", "lon", "value"])
        bins = table.pivot(index="lat", columns="lon", values="value").sort_index(ascending=False)
        return Field(lat=bins.index.to_numpy(), lon=body.coordinates.east_lon(bins.columns.to_numpy()), values={"": bins.where(bins < 9999).to_numpy()})
    return read


def netcdf_grid(variable="", scale=1.0, file=""):
    """Reader for one map in a netCDF file with latitude and longitude coordinates, called lat and lon, latitude and longitude, or y and x (the crust thickness grids, the EMIT mineral maps, GMT grids of gravity and density): the variable named, or the only one there is; file picks the file when the download has several. A grid that repeats its first meridian at 360 degrees has that column dropped."""
    def read(dataset, body):
        with xr.open_dataset(next(path for path in sorted(dataset.path.iterdir()) if path.suffix in (".nc", ".grd") and file in path.name)) as data:
            name = variable or next(name for name, values in data.data_vars.items() if values.ndim == 2)
            lat, lon = (next(d for d in data[name].dims if d in names) for names in (("lat", "latitude", "y"), ("lon", "longitude", "x")))
            values = data[name].sortby(lat, ascending=False).transpose(lat, lon)
            if float(values[lon][-1] - values[lon][0]) >= 360:
                values = values.isel({lon: slice(0, -1)})
            return Field(lat=values[lat].values.astype("float64"), lon=body.coordinates.east_lon(values[lon].values.astype("float64")), values={"": values.values.astype("float64") * scale})
    return read


def crust1_thickness(dataset, body):
    """CRUST1.0 crust thickness in km, as the model's own program gives it (crsthk: ice, sediments and crystalline crust, without water): crust1.bnds has one line per 1 degree cell from 89.5 N, 179.5 W eastwards then southwards, with the depths of nine boundaries in km; the thickness is the bottom of the water minus the Moho."""
    bounds = np.loadtxt(dataset.path / "crust1.bnds").reshape(180, 360, 9)
    return Field(lat=89.5 - np.arange(180), lon=-179.5 + np.arange(360), values={"": bounds[:, :, 1] - bounds[:, :, 8]})


def prospector_elements(column, factor=1.0, bins="5deg"):
    """Reader for one column of the Lunar Prospector gamma ray element abundances, times factor: tables of equal-area pixels (bins of 2, 5 or 20 degrees at the equator, wider in longitude towards the poles), each row giving the pixel's index, its south, north, west and east edges, then average atomic mass, neutron density, weight fractions of MgO, Al2O3, SiO2, CaO, TiO2 and FeO, and K, Th and U in ppm. Every pixel is drawn over its own box on a half degree grid."""
    names = ["index", "south", "north", "west", "east", "AM", "NEUTRON_DEN", "W_MGO", "W_AL2O3", "W_SIO2", "W_CAO", "TIO2", "W_FEO", "W_K", "W_TH", "W_U"]

    def read(dataset, body):
        table = pd.read_csv(dataset.path / f"lpgrs_high1_elem_abundance_{bins}.tab", sep=r"\s+", header=None, usecols=range(16), names=names)
        lat, lon = 89.75 - 0.5 * np.arange(360), -179.75 + 0.5 * np.arange(720)
        values = np.full((360, 720), np.nan)
        for row in table.itertuples():
            values[np.ix_((lat > row.south) & (lat < row.north), (lon > row.west) & (lon < row.east))] = getattr(row, column) * factor
        return Field(lat=lat, lon=lon, values={"": values})
    return read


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


def global_mosaic(dataset, body, scale=None):
    """A global elevation model as one GeoTIFF from 180 west to 180 east with the north pole at the top (the USGS mosaics of the Moon and Mars): pixels in degrees, or in metres on an equirectangular map. Stored numbers are turned into metres with the file's own scale, or with scale where the file does not carry it."""
    src = rasterio.open(dataset.on_disk()[0])
    scale, offset = src.scales[0] if scale is None else scale, src.offsets[0]

    def read_rows(top, bottom):
        return src.read(1, window=Window(0, top, src.width, bottom - top), masked=True).astype("float64").filled(np.nan) * scale + offset

    pixel_deg = src.res[0] if src.crs.is_geographic else 360 / src.width
    return Dem(read_rows=read_rows, row_lat=90 - pixel_deg * (np.arange(src.height) + 0.5), col_lon=body.coordinates.east_lon(-180 + pixel_deg * (np.arange(src.width) + 0.5)))


def half_metres(dataset, body):
    """The 118 m LOLA model of the Moon: 16-bit numbers that are half metres. Its ISIS label says so (Multiplier = 0.5), the GeoTIFF itself does not."""
    return global_mosaic(dataset, body, scale=0.5)


# ----------------------------------------------------------------------------- large rasters

def raster(file="*.tif", nodata=None, scale=None, offset=None, band=1, crs=None):
    """Reader for GeoTIFFs of any size and map projection, read a strip at a time: the files of the download matching file (also inside its unzipped folders).

    One file with rows of latitude and columns of longitude (in degrees, or in metres on a cylindrical map such as the USGS mosaics) is read as it is, wherever it starts and whichever way longitude is counted. A file on another projection (polar stereographic, Homolosine) is first put on a lat/lon grid of about its own pixel size, each pixel taking the value of the nearest one, and several files are put on one such grid together, the first with a value winning.
    nodata is a value that means no data besides what the file itself marks; scale and offset turn stored values into the unit (the file's own when not given); crs is the projection of a file that does not say its own, such as "EPSG:4326" for plain degrees.
    """
    def read(dataset, body):
        sources = [rasterio.open(path) for path in sorted(dataset.path.rglob(file))]
        if not sources:
            raise FileNotFoundError(f"no {file} in {dataset.path}")

        def values(stored, src):
            out = stored.astype("float64").filled(np.nan)
            if nodata is not None:
                out[out == nodata] = np.nan
            return out * (src.scales[band - 1] if scale is None else scale) + (src.offsets[band - 1] if offset is None else offset)

        src = sources[0]
        if src.crs is None and crs is None:
            raise ValueError(f"{src.name} says nothing about its map projection: give the reader a crs")
        crs_ = CRS.from_user_input(crs) if src.crs is None else CRS.from_wkt(src.crs.to_wkt())
        cylindrical = rows_are_latitudes(crs_)
        if len(sources) == 1 and cylindrical:
            x = src.transform.c + src.transform.a * (np.arange(src.width) + 0.5)
            y = src.transform.f + src.transform.e * (np.arange(src.height) + 0.5)
            if not crs_.is_geographic:
                to_degrees = Transformer.from_crs(crs_, crs_.geodetic_crs, always_xy=True)
                x, y = to_degrees.transform(x, np.full_like(x, y[len(y) // 2]))[0], to_degrees.transform(np.full_like(y, x[len(x) // 2]), y)[1]
            if y[0] < y[-1]:                # rows from the south: hand them over north first
                return Raster(read_rows=lambda top, bottom: values(src.read(band, window=Window(0, src.height - bottom, src.width, bottom - top), masked=True), src)[::-1], row_lat=y[::-1], col_lon=body.coordinates.east_lon(x))
            return Raster(read_rows=lambda top, bottom: values(src.read(band, window=Window(0, top, src.width, bottom - top), masked=True), src), row_lat=y, col_lon=body.coordinates.east_lon(x))

        degrees = rasterio.crs.CRS.from_wkt(crs_.geodetic_crs.to_wkt())
        finest = min(calculate_default_transform(each.crs, degrees, each.width, each.height, *each.bounds)[0].a for each in sources)
        cols = min(43200, 2 * round(180 / finest))          # no finer than 30 arc-seconds: enough for cells of tens of km
        pixel = 360 / cols
        warped = [WarpedVRT(each, crs=degrees, transform=from_origin(-180, 90, pixel, pixel), width=cols, height=cols // 2, resampling=Resampling.nearest) for each in sources]

        def read_rows(top, bottom):
            out = np.full((bottom - top, cols), np.nan)
            for vrt, each in zip(warped, sources):
                found = values(vrt.read(band, window=Window(0, top, cols, bottom - top), masked=True), each)
                out = np.where(np.isnan(out), found, out)
            return out

        return Raster(read_rows=read_rows, row_lat=90 - pixel * (np.arange(cols // 2) + 0.5), col_lon=-180 + pixel * (np.arange(cols) + 0.5))
    return read


def black_marble(layer="NearNadir_Composite_Snow_Free"):
    """Reader for NASA Black Marble yearly night lights (VNP46A4) in nW/cm2/sr: HDF5 tiles of 10 by 10 degrees and 2400 pixels a side, named h<column from 180 west>v<row from 90 north>, stitched as they are read. Tiles of open sea do not exist and read as no data. layer is one of the product's composites: near-nadir, off-nadir or all angles, each with or without snow-covered nights."""
    def read(dataset, body):
        import netCDF4
        tiles = {(int(v), int(h)): path for path in dataset.on_disk() for h, v in re.findall(r"\.h(\d\d)v(\d\d)\.", path.name)}
        size, opened = 2400, {}

        def tile(key):
            if key not in opened:
                opened[key] = netCDF4.Dataset(tiles[key])
            return opened[key]["HDFEOS/GRIDS/VIIRS_Grid_DNB_2d/Data Fields"][layer]

        def read_rows(top, bottom):
            out = np.full((bottom - top, 36 * size), np.nan)
            for row in range(top // size, (bottom - 1) // size + 1):
                start, stop = max(top, row * size), min(bottom, (row + 1) * size)
                for col in range(36):
                    if (row, col) in tiles:
                        out[start - top:stop - top, col * size:(col + 1) * size] = np.ma.filled(tile((row, col))[start - row * size:stop - row * size, :].astype("float64"), np.nan)
            return out

        pixel = 10 / size
        return Raster(read_rows=read_rows, row_lat=90 - pixel * (np.arange(18 * size) + 0.5), col_lon=-180 + pixel * (np.arange(36 * size) + 0.5))
    return read


def fits_map(north, south, west=-180.0, east=180.0):
    """Reader for a map stored as a FITS image without its own georeferencing (the Diviner team's Moon maps): rows from north to south and columns from west to east, as its label says. The first two-dimensional image of the file is read a strip at a time, with the file's own scale, zero point and blank value. A map with one more pixel each way than whole pixels per degree has its pixels on the grid lines: its last column repeats the first and is dropped."""
    def read(dataset, body):
        path = next(path for path in dataset.on_disk() if path.suffix == ".fits")
        with open(path, "rb") as file:
            at = 0
            while True:                                         # headers are blocks of 2880 bytes of 80-character cards, ending with END
                cards, at = {}, at
                while "END" not in cards:
                    block = file.read(2880).decode("ascii")
                    at += 2880
                    cards.update({block[k:k + 8].strip(): block[k + 10:k + 80].split("/")[0].strip().strip("'").strip() for k in range(0, 2880, 80)})
                if cards.get("NAXIS") == "2":
                    break
                size = abs(int(cards["BITPIX"])) // 8 * int(np.prod([int(cards[f"NAXIS{k}"]) for k in range(1, int(cards["NAXIS"]) + 1)])) if cards["NAXIS"] != "0" else 0
                at += -(-size // 2880) * 2880
                file.seek(at)
        bits, width, height = int(cards["BITPIX"]), int(cards["NAXIS1"]), int(cards["NAXIS2"])
        stored = np.memmap(path, dtype=np.dtype({8: "u1", 16: "i2", 32: "i4", -32: "f4", -64: "f8"}[bits]).newbyteorder(">"), mode="r", offset=at, shape=(height, width))
        scale, zero, blank = float(cards.get("BSCALE", 1)), float(cards.get("BZERO", 0)), cards.get("BLANK")
        on_lines = (width - 1) % round(east - west) == 0 and width % round(east - west) != 0
        cols = width - 1 if on_lines else width
        pixel = (east - west) / cols

        def read_rows(top, bottom):
            values = stored[top:bottom, :cols].astype("float64")
            if blank is not None:
                values[values == float(blank)] = np.nan
            return values * scale + zero

        return Raster(read_rows=read_rows, row_lat=north - pixel * (np.arange(height) + (0 if on_lines else 0.5)), col_lon=body.coordinates.east_lon(west + pixel * (np.arange(cols) + (0 if on_lines else 0.5))))
    return read


def text_grid(file="", nodata=None, offset=0.0, **statistics):
    """Reader for global maps written as plain numbers, one line per row of latitude from the north pole and one number per column of longitude eastward from 0 (the Mars Climate Sounder maps): one file, or one per statistic over time (mean=, max=, min=; range is worked out from max and min). The positions come from the size of the map; in the Sounder's own files of positions the longitudes are the same and the latitudes lack one row.
    nodata is the number that means no data; offset is added to the values (-273.15 for kelvin).
    """
    def read(dataset, body):
        maps = {name: np.loadtxt(dataset.path / path) for name, path in (statistics or {"": file}).items()}
        maps = {name: np.where(values == nodata, np.nan, values) + offset for name, values in maps.items()}
        if "max" in maps and "min" in maps:
            maps["range"] = maps["max"] - maps["min"]
        rows, columns = next(iter(maps.values())).shape
        return Field(lat=90 - 180 / rows * (np.arange(rows) + 0.5), lon=body.coordinates.east_lon(360 / columns * (np.arange(columns) + 0.5)), values=maps)
    return read


def pds3_map(file="*.lbl", band=0, nodata=None):
    """Reader for a global map in a PDS3 image with its label beside it (TES thermal inertia, OMEGA minerals, GMM-3 gravity, the Kaguya magnetic map): a plain grid of latitude by longitude whose label gives its size, number type, scale, offset, missing value and edges. Read a strip at a time, from the label's own words rather than through a map library, as these labels differ in how they say where longitude starts. band picks one of several bands stored sample by sample; nodata is a value meaning no data besides the label's own."""
    def read(dataset, body):
        path = next(iter(sorted(dataset.path.rglob(file))), None)
        if path is None:
            raise FileNotFoundError(f"no {file} in {dataset.path}")
        label = dict(re.findall(r"(?m)^\s*(\^?[A-Z_]+)\s*=\s*\(?\s*\"?([^\"\r\n<,)]+)", path.read_text(errors="replace")))
        number = lambda key, default=None: float(label[key].split()[0]) if key in label else default
        kind, bits, bands = label["SAMPLE_TYPE"].strip(), int(number("SAMPLE_BITS")), int(number("BANDS", 1))
        order = "<" if kind.startswith(("PC_", "LSB_", "VAX_")) else ">"
        dtype = np.dtype(f"{order}{'f' if 'REAL' in kind else 'u' if 'UNSIGNED' in kind else 'i'}{bits // 8}")
        lines, samples = int(number("LINES")), int(number("LINE_SAMPLES"))
        image = next(candidate for candidate in (path.with_name(label["^IMAGE"].strip()), path.with_name(label["^IMAGE"].strip().lower()), path.with_suffix(".img"), path.with_suffix(".IMG")) if candidate.exists())
        stored = np.memmap(image, dtype=dtype, mode="r", offset=image.stat().st_size - lines * samples * bands * dtype.itemsize, shape=(lines, samples, bands))
        scale, offset = number("SCALING_FACTOR", 1.0), number("OFFSET", 0.0)
        missing = [value for value in (number("MISSING_CONSTANT"), number("INVALID_CONSTANT"), number("CORE_NULL"), nodata) if value is not None]
        north, south, west, east = number("MAXIMUM_LATITUDE"), number("MINIMUM_LATITUDE"), number("WESTERNMOST_LONGITUDE"), number("EASTERNMOST_LONGITUDE")

        def read_rows(top, bottom):
            values = stored[top:bottom, :, band].astype("float64")
            for value in missing:
                values[values == value] = np.nan
            return values * scale + offset

        return Raster(read_rows=read_rows, row_lat=north - (north - south) / lines * (np.arange(lines) + 0.5), col_lon=body.coordinates.east_lon(west + (east - west) / samples * (np.arange(samples) + 0.5)))
    return read


def mgs_magnetic(dataset, body):
    """The Mars Global Surveyor map of the crustal magnetic field (Connerney et al. 2005) in nT: after a header, one line per degree bin with the change of the radial field along the orbit, the radius it was measured at, latitude and east longitude from 0.5 to 359.5. A bin without measurements holds exactly 0."""
    lines = [line.split() for line in dataset.on_disk()[0].read_text().splitlines()]
    table = pd.DataFrame([line for line in lines if len(line) == 4 and "=" not in line], columns=["value", "radius", "lat", "lon"]).astype(float)
    bins = table.pivot(index="lat", columns="lon", values="value").sort_index(ascending=False)
    return Field(lat=bins.index.to_numpy(), lon=body.coordinates.east_lon(bins.columns.to_numpy()), values={"": bins.where(bins != 0).to_numpy()})


# ----------------------------------------------------------------------------- outlines

def polygons(file="*.shp", layer="", where=None, pixels=7200, whole=False):
    """Reader for the share of the ground (%) inside the polygons of a vector file (a shapefile, or a layer of a geodatabase whose name contains layer): the polygons are drawn in the file's own map projection on a canvas of at most pixels a side, 100 inside and 0 outside, so outlines around a pole or across 180 degrees keep their shape. where = (field, pattern) keeps only the outlines whose field matches the pattern (a regular expression, ignoring case), such as the units of a geologic map called volcanic; the others count as outside. Ground beyond the box around all the outlines of the file has no value, unless whole says the file covers the whole body (in degrees): then it is 0 there."""
    def read(dataset, body):
        path = next(iter(sorted(dataset.path.rglob(file))), None)
        if path is None:
            raise FileNotFoundError(f"no {file} in {dataset.path}")
        name = next(name for name, kind in pyogrio.list_layers(path) if layer.lower() in name.lower() and kind and "Polygon" in kind)
        info = pyogrio.read_info(path, layer=name, force_total_bounds=True)
        west, south, east, north = info["total_bounds"]
        if whole:
            west, south, east, north = (0, -90, 360, 90) if east > 180 else (-180, -90, 180, 90)
        size = max(east - west, north - south) / pixels
        canvas = np.zeros((int(np.ceil((north - south) / size)), int(np.ceil((east - west) / size))), dtype="uint8")
        for start in range(0, info["features"], 20000):         # a part at a time: the largest files hold hundreds of thousands of outlines
            part = pyogrio.read_dataframe(path, layer=name, columns=[where[0]] if where else [], skip_features=start, max_features=20000)
            shapes = part.geometry[part[where[0]].astype(str).str.contains(where[1], case=False, regex=True)] if where else part.geometry
            rasterize([(shape, 100) for shape in shapes if shape is not None and not shape.is_empty], out=canvas, transform=from_origin(west, north, size, size))
        x, y = west + size * (np.arange(canvas.shape[1]) + 0.5), north - size * (np.arange(canvas.shape[0]) + 0.5)
        crs = CRS.from_user_input(info["crs"])
        if crs.is_geographic:
            return Field(lat=y, lon=body.coordinates.east_lon(x), values={"": canvas.astype("float64")})
        if rows_are_latitudes(crs):
            to_degrees = Transformer.from_crs(crs, crs.geodetic_crs, always_xy=True)
            return Field(lat=to_degrees.transform(np.full_like(y, x[len(x) // 2]), y)[1], lon=body.coordinates.east_lon(to_degrees.transform(x, np.full_like(x, y[len(y) // 2]))[0]), values={"": canvas.astype("float64")})
        lon, lat = Transformer.from_crs(crs, crs.geodetic_crs, always_xy=True).transform(*np.meshgrid(x, y))
        return Field(lat=lat, lon=body.coordinates.east_lon(lon), values={"": canvas.astype("float64")})
    return read


# ----------------------------------------------------------------------------- positions of things

def holocene_volcanoes(types=""):
    """Reader for Smithsonian GVP Holocene volcanoes. types, if given, keeps only volcanoes whose VolcanoType matches it (a regular expression, ignoring case)."""
    def read(dataset, body):
        volcanoes = pd.read_csv(dataset.on_disk()[0]).rename(columns={"LatitudeDecimal": "lat", "LongitudeDecimal": "lon"}).dropna(subset=["lat", "lon"])
        if types:
            volcanoes = volcanoes[volcanoes.VolcanoType.str.contains(types, case=False, na=False)]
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


def robbins_moon_craters(dataset, body):
    """Robbins 2018 lunar craters of 1 km and larger, from the table inside the unzipped bundle (LAT_CIRC_IMG, LON_CIRC_IMG from 0 to 360 east, DIAM_CIRC_IMG in km)."""
    craters = pd.read_csv(next(dataset.path.rglob("lunar_crater_database_robbins_2018.csv")), usecols=["LAT_CIRC_IMG", "LON_CIRC_IMG", "DIAM_CIRC_IMG"])
    return pd.DataFrame({"lat": craters.LAT_CIRC_IMG, "lon": body.coordinates.east_lon(craters.LON_CIRC_IMG), "diameter_km": craters.DIAM_CIRC_IMG})


def mars_cave_candidates(dataset, body):
    """Mars Global Cave Candidate Catalog (Cushing 2016), from the table inside the unzipped archive. Columns are taken by position, in the order its label gives (ID, longitude from 0 to 360 east, latitude, type code, priority, diameter, depth, comment): the table's own header row names them in a different order."""
    caves = pd.read_csv(next(dataset.path.rglob("Mars_Cave_Catalog.csv")), skiprows=1, header=None, names=["id", "lon", "lat", "type", "priority", "apc_diameter", "apc_depth", "comment"])
    return caves.assign(lon=body.coordinates.east_lon(caves.lon))


def vector_points(file="*.shp", every=0.0, where=None):
    """Reader for the positions in a vector file in degrees: its points, or for lines the points along them, no further apart than every degrees (lines drawn with long straight pieces would otherwise look further away than they are). where = (field, pattern) keeps only the features whose field matches the pattern (a regular expression, ignoring case), such as the named features of one kind."""
    def read(dataset, body):
        features = pyogrio.read_dataframe(next(iter(sorted(dataset.path.rglob(file)))), columns=[where[0]] if where else [])
        shapes = features.geometry[features[where[0]].astype(str).str.contains(where[1], case=False, regex=True)] if where else features.geometry
        places = shapely.get_coordinates(shapes.segmentize(every).values if every else shapes.values)
        return pd.DataFrame({"lat": places[:, 1], "lon": body.coordinates.east_lon(places[:, 0])})
    return read


def table_points(file="*.csv", lon=0, lat=1):
    """Reader for positions in a plain table: the columns lon and lat in degrees, by number in a table without a header row, by name in one with."""
    def read(dataset, body):
        table = pd.read_csv(next(iter(sorted(dataset.path.rglob(file)))), header=0 if isinstance(lon, str) else None, usecols=[lon, lat]).dropna()
        return pd.DataFrame({"lat": table[lat].astype(float), "lon": body.coordinates.east_lon(table[lon].astype(float))})
    return read
