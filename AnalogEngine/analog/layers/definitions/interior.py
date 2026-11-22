"""Crust and interior: what lies under the surface, measured by gravity, seismology and magnetism. The nearest thing every body has to continents and ocean floors is a thick and a thin crust: Earth's continents and oceans, the Moon's highlands and maria, Mars's southern highlands and northern lowlands."""
from ..layer import Layer, Function, Source
from ..readers import crust1_thickness, netcdf_grid, raster


CRUST = Function(id="crust_thickness", name="Crust thickness", unit="km", values="field", sources=[Source(dataset="earth_crust", read=crust1_thickness), Source(dataset="moon_crust", read=netcdf_grid()), Source(dataset="mars_crust", read=netcdf_grid())])       # Earth from seismology (1 degree, with ice and sediments, without water); the Moon and Mars from gravity and topography, around a mean thickness their authors chose
MAGNETIC = Function(id="magnetic_anomaly", name="Magnetic anomaly of the crust", unit="nT", values="field", sources=[Source(dataset="earth_magnetic", read=raster(crs="EPSG:4326"))])        # at 4 km altitude; the file gives its corner and pixel size in degrees but names no projection

INTERIOR = Layer(id="interior", name="Crust and interior", about="Crust thickness and the magnetism of the crust", functions=[CRUST, MAGNETIC])
