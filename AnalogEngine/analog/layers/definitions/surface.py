"""Surface properties: what the top of the ground is made of, as far as it matters for driving, digging and walking on it."""
from ..layer import Layer, Function, Source
from ..readers import raster, fits_map, pds3_map, text_grid


SAND = Function(id="sand", name="Sand in the topsoil", unit="%", values="field", sources=[Source(dataset="soil_sand", read=raster("sand_0-5cm_mean_5000.tif", scale=0.1)), Source(dataset="soil_sand_all", read=raster("sand_0-5cm_mean_1000.tif", scale=0.1))])        # SoilGrids stores g/kg; the deeper layers of soil_sand_all are on disk beside the topsoil but not read
ROCKS = Function(id="rocks", name="Rock abundance (share of the surface that is rock)", unit="%", values="field", sources=[Source(dataset="moon_rocks", read=raster(scale=100)), Source(dataset="mars_map_pictures")])        # the Moon map stores a fraction, 70 S to 70 N; Mars rock abundance is only published as a picture
THERMAL_INERTIA = Function(id="thermal_inertia", name="Thermal inertia", unit="J/m2/K/s^0.5", values="field", sources=[Source(dataset="mars_thermal_inertia", read=pds3_map("global_ti*.lbl", nodata=0)), Source(dataset="mars_thermal_inertia_20ppd", read=pds3_map("global_ti_night_2007.lbl", nodata=0)), Source(dataset="mars_thermal_inertia_1km", read=raster("THEMIS_TI_*.tif")), Source(dataset="mars_mcs", read=text_grid("Figure_01.map", nodata=0)), Source(dataset="mars_thermal_inertia_picture")])       # three maps from TES and THEMIS, coarse to fine, and one from the Climate Sounder, pole to pole; the picture cannot give values
REGOLITH_THICKNESS = Function(id="regolith_thickness", name="Thickness of loose material over bedrock", unit="m", values="field", sources=[Source(dataset="earth_regolith", read=raster("average_soil*.tif"))])
REGOLITH = Function(id="regolith_h", name="Regolith H-parameter (depth over which loose regolith gets denser)", unit="m", values="field", sources=[Source(dataset="moon_thermal_inertia", read=fits_map(north=70, south=-70))])       # Hayne et al. 2017, from Diviner night temperatures: small where the top is dense or rocky, large where it is loose. The Moon counterpart of thermal inertia, in its own unit
DUNES = Function(id="dunes", name="Dune fields", unit="%", values="field", sources=[Source(dataset="mars_dunes_full")])        # the outlines are only in the 6 GB packages, which have not been looked into

SURFACE = Layer(id="surface", name="Surface properties", about="Sand, rock, how loose the ground is, and dunes", functions=[SAND, ROCKS, THERMAL_INERTIA, REGOLITH, REGOLITH_THICKNESS, DUNES])
