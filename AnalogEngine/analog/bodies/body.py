"""The standard description of a body. Every body file fills in the same parts, and the rest of the engine asks the body for what a task needs instead of keeping its own numbers.

    Shape         how big the body is: equatorial, polar and mean radius
    Coordinates   how positions on it are written: coordinate reference system, kind of latitude, prime meridian
    Grid          the cells it is divided into and their numbering (cell_id), worked out from its size
    Environment   surface conditions: gravity, length of day, pressure, temperature, sunlight

Positions in the engine are latitude north-positive and longitude east-positive from -180 to 180, in the body's kind of latitude (Coordinates.latitude).
"""
import numpy as np
import pandas as pd
from pyproj import CRS
from dataclasses import dataclass


CELL_KM = np.radians(0.5) * 6371.0      # Earth's 0.5 degree cell at Earth's mean radius, about 55.6 km. Every body's cells aim for this width, so a cell covers the same ground on every body


@dataclass(frozen=True)
class Shape:
    """The body as an ellipsoid of revolution."""
    equatorial_km: float
    polar_km: float
    mean_km: float          # volumetric mean radius: the sphere the engine uses for distances, slopes and cell sizes
    source: str

    @property
    def flattening(self):
        return 1 - self.polar_km / self.equatorial_km

    def ocentric_latitude(self, ographic_lat):
        """Planetocentric latitude (angle seen from the body's center) from planetographic latitude (angle of the surface's normal), for data written in the latter."""
        return np.degrees(np.arctan((self.polar_km / self.equatorial_km) ** 2 * np.tan(np.radians(ographic_lat))))


@dataclass(frozen=True)
class Coordinates:
    """How positions on the body are written in its standard data."""
    crs: str                # coordinate reference system code for pyproj and rasterio, from the EPSG or IAU registry
    latitude: str           # kind of latitude the body's data and grid use
    prime_meridian: str     # what longitude 0 is
    source: str

    def pyproj(self):
        return CRS(self.crs)

    @staticmethod
    def east_lon(lon, west_positive=False):
        """Longitude east-positive from -180 to 180, from data written 0 to 360 or west-positive."""
        lon = -np.asarray(lon) if west_positive else np.asarray(lon)
        return (lon + 180) % 360 - 180


@dataclass(frozen=True)
class Grid:
    """Global latitude/longitude cells and their numbering: cell_id = row * ncols + col, with row 0 at the north pole and col 0 at 180 degrees west."""
    nrows: int

    @classmethod
    def of_width(cls, width_km, radius_km):
        """The grid whose cells are closest to width_km wide on a sphere of radius_km, with a whole number of rows from pole to pole."""
        return cls(max(1, round(180 / np.degrees(width_km / radius_km))))

    @property
    def ncols(self):
        return 2 * self.nrows

    @property
    def size(self):
        return self.nrows * self.ncols

    @property
    def cell_deg(self):
        return 180 / self.nrows

    def row(self, lat):
        return np.clip((90 - np.asarray(lat)) // self.cell_deg, 0, self.nrows - 1).astype(int)

    def col(self, lon):
        """Column of each longitude, given -180 to 180 or 0 to 360 east."""
        return ((np.asarray(lon) + 180) % 360 // self.cell_deg).astype(int) % self.ncols

    def cell_id(self, lat, lon):
        """cell_id of the cell holding each (lat, lon). lat and lon broadcast like numpy arrays."""
        return self.row(lat) * self.ncols + self.col(lon)

    def centers(self, cell_id):
        """Latitude and longitude of the center of each cell."""
        row, col = np.divmod(np.asarray(cell_id), self.ncols)
        return 90 - self.cell_deg * (row + 0.5), -180 + self.cell_deg * (col + 0.5)

    def cells(self):
        """Every cell as a table of cell_id, lat and lon."""
        ids = np.arange(self.size)
        lat, lon = self.centers(ids)
        return pd.DataFrame({"cell_id": ids, "lat": lat, "lon": lon})

    def to_map(self, cell_id, values):
        """Values per cell as a (nrows, ncols) array for plotting, NaN where no value is given."""
        out = np.full((self.nrows, self.ncols), np.nan)
        row, col = np.divmod(np.asarray(cell_id), self.ncols)
        out[row, col] = values
        return out


@dataclass(frozen=True)
class Environment:
    """Surface conditions, for comparing places on Earth with the body."""
    gravity_ms2: float          # mean surface gravity
    day_hours: float            # solar day, sunrise to sunrise
    pressure_mbar: float        # surface pressure
    temperature_k: tuple        # typical daily range of surface temperature, (low, high)
    irradiance_wm2: float       # sunlight arriving at the body's mean distance from the Sun
    source: str


@dataclass(frozen=True)
class Body:
    id: str                 # used in code, registries and file names
    name: str               # shown to people
    shape: Shape
    coordinates: Coordinates
    environment: Environment

    @property
    def grid(self):
        return Grid.of_width(CELL_KM, self.shape.mean_km)

    @property
    def cell_km(self):
        """Real width of a cell: north-south everywhere, east-west at the equator."""
        return np.radians(self.grid.cell_deg) * self.shape.mean_km
