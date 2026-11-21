"""Earth."""
from ..body import Body, Shape, Coordinates, Environment


FACT_SHEET = "NASA Earth Fact Sheet, https://nssdc.gsfc.nasa.gov/planetary/factsheet/earthfact.html"

SHAPE = Shape(equatorial_km=6378.137, polar_km=6356.752, mean_km=6371.000, source=FACT_SHEET)
COORDINATES = Coordinates(crs="EPSG:4326", latitude="geodetic (WGS 84 ellipsoid)", prime_meridian="IERS Reference Meridian (Greenwich)", source="EPSG registry, EPSG:4326 (WGS 84)")
ENVIRONMENT = Environment(gravity_ms2=9.820, day_hours=24.0, pressure_mbar=1014, temperature_k=(283, 293), irradiance_wm2=1361.0, source=FACT_SHEET)       # temperature: the fact sheet's global diurnal range

EARTH = Body(id="earth", name="Earth", shape=SHAPE, coordinates=COORDINATES, environment=ENVIRONMENT)
