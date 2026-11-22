"""Surface properties: what the top of the ground is made of, as far as it matters for driving, digging and walking on it."""
from ..layer import Layer, Function, Source
from ..readers import raster


SAND = Function(id="sand", name="Sand in the topsoil", unit="%", values="field", sources=[Source(dataset="soil_sand", read=raster("sand_0-5cm_mean_5000.tif", scale=0.1)), Source(dataset="soil_sand_all", read=raster("sand_0-5cm_mean_1000.tif", scale=0.1))])        # SoilGrids stores g/kg; the deeper layers of soil_sand_all are on disk beside the topsoil but not read
ROCKS = Function(id="rocks", name="Rock abundance", unit="", values="field", sources=[Source(dataset="moon_rocks", read=raster()), Source(dataset="mars_map_pictures")])        # Mars rock abundance is only published as a picture
THERMAL_INERTIA = Function(id="thermal_inertia", name="Thermal inertia", unit="J/m2/K/s^0.5", values="field", sources=[Source(dataset="mars_thermal_inertia", read=raster()), Source(dataset="moon_thermal_inertia")])       # the Moon map is the H-parameter (a depth scale, in a FITS file): a reader for it has to turn it into thermal inertia
DUNES = Function(id="dunes", name="Dune fields", unit="%", values="field", sources=[Source(dataset="mars_dunes")])        # outlines in a package of several shapefiles: which one is the dune fields has to be seen first

SURFACE = Layer(id="surface", name="Surface properties", about="Sand, rock, how loose the ground is, and dunes", functions=[SAND, ROCKS, THERMAL_INERTIA, DUNES])
