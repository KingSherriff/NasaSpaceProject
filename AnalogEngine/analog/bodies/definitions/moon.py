"""The Moon."""
from ..body import Body, Shape, Coordinates, Environment


FACT_SHEET = "NASA Moon Fact Sheet, https://nssdc.gsfc.nasa.gov/planetary/factsheet/moonfact.html"
IAU = "Archinal et al. 2018, Report of the IAU Working Group on Cartographic Coordinates and Rotational Elements: 2015, https://doi.org/10.1007/s10569-017-9805-5"

SHAPE = Shape(equatorial_km=1738.1, polar_km=1736.0, mean_km=1737.4, source=FACT_SHEET)
COORDINATES = Coordinates(crs="IAU_2015:30100", latitude="planetocentric", prime_meridian="mean direction of Earth (mean Earth/polar axis system)", source=IAU)
ENVIRONMENT = Environment(gravity_ms2=1.62, day_hours=29.53 * 24, pressure_mbar=3e-12, temperature_k=(95, 390), irradiance_wm2=1361.0, source=FACT_SHEET)    # day: synodic period of 29.53 days; pressure: at night (3 x 10^-15 bar), the day value is not measured; temperature: at the equator

MOON = Body(id="moon", name="Moon", shape=SHAPE, coordinates=COORDINATES, environment=ENVIRONMENT)
