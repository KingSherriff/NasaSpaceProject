"""Land cover and vegetation: what covers the ground. Earth only."""
from ..layer import Layer, Function, Source
from ..readers import worldclim_land, modis_land_cover, gedi_biomass


LAND = Function(id="land", name="Land", unit="%", values="field", sources=[Source(dataset="worldclim", read=worldclim_land)])
WATER = Function(id="water", name="Water", unit="%", values="field", sources=[Source(dataset="modis", read=modis_land_cover(0))])
FOREST = Function(id="forest", name="Forest", unit="%", values="field", sources=[Source(dataset="modis", read=modis_land_cover(1, 2, 3, 4, 5))])
URBAN = Function(id="urban", name="Built-up", unit="%", values="field", sources=[Source(dataset="modis", read=modis_land_cover(13))])
SNOW = Function(id="snow", name="Snow and ice", unit="%", values="field", sources=[Source(dataset="modis", read=modis_land_cover(15))])
BARE = Function(id="bare", name="Bare ground", unit="%", values="field", sources=[Source(dataset="modis", read=modis_land_cover(16))])
BIOMASS = Function(id="biomass", name="Aboveground biomass", unit="Mg/ha", values="field", sources=[Source(dataset="gedi", read=gedi_biomass)])        # GEDI covers 52 N to 52 S only

LAND_COVER = Layer(id="land_cover", name="Land cover and vegetation", about="Share of land, water, forest, built-up, snow and ice, and bare ground, and how much vegetation there is", functions=[LAND, WATER, FOREST, URBAN, SNOW, BARE, BIOMASS])
