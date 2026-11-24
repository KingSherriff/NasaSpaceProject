"""Terrain: the shape of the ground, from global elevation models. The same method runs on every body (methods.terrain); the first source of each body has pixels of about 460 to 475 m, so slope and roughness compare between bodies. The finer models are there for looking at one body in more detail."""
from ..layer import Layer, Function, Source
from ..readers import etopo_tiles, lola_grid, global_mosaic, half_metres


ELEVATION = Function(id="elevation", name="Elevation", unit="m", values="field", extra_stats=("p05", "p95", "range", "relief", "hypsometry"), sources=[Source(dataset="etopo", read=etopo_tiles), Source(dataset="moon_lola", read=lola_grid), Source(dataset="moon_lola_118m", read=half_metres), Source(dataset="mars_mola", read=global_mosaic), Source(dataset="mars_mola_hrsc", read=global_mosaic)])
SLOPE = Function(id="slope", name="Slope", unit="degrees", values="field", sources=[Source(dataset="etopo", read=etopo_tiles, derive="slope"), Source(dataset="moon_lola", read=lola_grid, derive="slope"), Source(dataset="moon_lola_118m", read=half_metres, derive="slope"), Source(dataset="mars_mola", read=global_mosaic, derive="slope"), Source(dataset="mars_mola_hrsc", read=global_mosaic, derive="slope")])
ROUGHNESS = Function(id="roughness", name="Roughness (terrain ruggedness index)", unit="m", values="field", sources=[Source(dataset="etopo", read=etopo_tiles, derive="roughness"), Source(dataset="moon_lola", read=lola_grid, derive="roughness"), Source(dataset="moon_lola_118m", read=half_metres, derive="roughness"), Source(dataset="mars_mola", read=global_mosaic, derive="roughness"), Source(dataset="mars_mola_hrsc", read=global_mosaic, derive="roughness")])

TERRAIN = Layer(id="terrain", name="Terrain", about="Elevation, slope and roughness within each cell", functions=[ELEVATION, SLOPE, ROUGHNESS])
