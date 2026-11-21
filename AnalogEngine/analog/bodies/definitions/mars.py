"""Mars."""
from ..body import Body, Shape, Coordinates, Environment


FACT_SHEET = "NASA Mars Fact Sheet, https://nssdc.gsfc.nasa.gov/planetary/factsheet/marsfact.html"
IAU = "Archinal et al. 2018, Report of the IAU Working Group on Cartographic Coordinates and Rotational Elements: 2015, https://doi.org/10.1007/s10569-017-9805-5"

SHAPE = Shape(equatorial_km=3396.2, polar_km=3376.2, mean_km=3389.5, source=FACT_SHEET)
COORDINATES = Coordinates(crs="IAU_2015:49900", latitude="planetocentric", prime_meridian="crater Airy-0", source=IAU)     # older Mars data may be planetographic and west-positive (IAU_2015:49901): convert with SHAPE.ocentric_latitude and Coordinates.east_lon
ENVIRONMENT = Environment(gravity_ms2=3.73, day_hours=24.6597, pressure_mbar=6.36, temperature_k=(184, 242), irradiance_wm2=586.2, source=FACT_SHEET)      # pressure: at the mean radius, 4.0 to 8.7 by season; temperature: at the Viking 1 lander site

MARS = Body(id="mars", name="Mars", shape=SHAPE, coordinates=COORDINATES, environment=ENVIRONMENT)
