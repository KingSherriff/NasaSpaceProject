"""Temperature of the air and of the ground surface, in degrees C whatever unit a source uses. Air temperature only exists where there is an atmosphere; surface temperature compares across every body."""
from ..layer import Layer, Function, Source
from ..readers import worldclim_bio, modis_lst, diviner_temperature, reanalysis, raster


# Every source gives statistics over time first (mean, max, min, range). What the time samples are differs by source and is said in its reader: months for WorldClim and MODIS, local-time bins for Diviner, every 1 or 2 hours of the years covered for the Mars reanalyses.
AIR = Function(id="air", name="Air temperature (near the ground)", unit="C", values="field", sources=[Source(dataset="worldclim", read=worldclim_bio(mean=1, max=5, min=6, range=7)), Source(dataset="mars_climate", read=reanalysis("temp", level="lev")), Source(dataset="mars_climate_all", read=reanalysis("temp", level="lev")), Source(dataset="mars_emars", read=reanalysis("T", level="pfull", files="anal_mean"))])      # WorldClim: 2 m above the ground; the Mars reanalyses: their lowest model level
SURFACE = Function(id="surface", name="Surface temperature", unit="C", values="field", sources=[Source(dataset="modis_lst", read=modis_lst), Source(dataset="modis_lst_all", read=modis_lst), Source(dataset="moon_temperature", read=diviner_temperature), Source(dataset="mars_climate", read=reanalysis("tsurf")), Source(dataset="mars_climate_all", read=reanalysis("tsurf")), Source(dataset="mars_emars_all", read=reanalysis("ts", files="back_mean"))])      # EMARS has surface temperature only in its background files, which are part of mars_emars_all
GROUND = Function(id="ground", name="Ground temperature at the top of the permafrost (yearly mean)", unit="C", values="field", sources=[Source(dataset="permafrost_temperature", read=raster("*MAGTM*.tif"))])      # modelled north of 25 N and on ice-free Antarctic ground only

TEMPERATURE = Layer(id="temperature", name="Temperature", about="Air, ground surface and frozen ground temperature", functions=[AIR, SURFACE, GROUND])
