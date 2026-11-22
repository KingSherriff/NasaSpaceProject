"""Light and dust: how much sunlight arrives, how much of it the ground reflects, how much dust hangs in the air, and where the Sun never reaches."""
from ..layer import Layer, Function, Source
from ..readers import worldclim_monthly, modis_cmg, reanalysis, dust_scenario, raster, polygons, fits_map


WHITE_SKY = modis_cmg("Albedo_WSA_shortwave", fill=32767, scale=0.001)                                      # MODIS gives albedo under diffuse light (white sky, WSA) and under direct sun (black sky, BSA); the layer name here picks which
AEROSOL = modis_cmg("AOD_550_Dark_Target_Deep_Blue_Combined_Mean_Mean", fill=-9999, scale=0.001)            # optical depth at 550 nm, the monthly mean of the combined land and ocean retrieval

SUNLIGHT = Function(id="sunlight", name="Sunlight reaching the ground", unit="kJ/m2/day", values="field", sources=[Source(dataset="worldclim_srad", read=worldclim_monthly("srad"))])
ALBEDO = Function(id="albedo", name="Albedo (share of light reflected)", unit="", values="field", sources=[Source(dataset="modis_albedo", read=WHITE_SKY), Source(dataset="modis_albedo_all", read=WHITE_SKY), Source(dataset="mars_albedo", read=raster())])
SCATTERING = Function(id="scattering_albedo", name="Single-scattering albedo at 604 nm (Hapke)", unit="", values="field", sources=[Source(dataset="moon_reflectance", read=fits_map(north=70, south=-70))])       # how bright the grains themselves are, from LROC WAC: related to albedo but not the same quantity, so a function of its own
DUST = Function(id="dust", name="Dust and haze in the air (optical depth)", unit="", values="field", sources=[Source(dataset="modis_aerosol", read=AEROSOL), Source(dataset="modis_aerosol_all", read=AEROSOL), Source(dataset="mars_climate", read=reanalysis("dustcol", offset=0)), Source(dataset="mars_climate_all", read=reanalysis("dustcol", offset=0)), Source(dataset="mars_dust", read=dust_scenario()), Source(dataset="mars_dust_all", read=dust_scenario())])       # Earth is measured in visible light and Mars in the infrared, so compare ranks within a body, not the numbers
SHADOW = Function(id="permanent_shadow", name="Permanent shadow", unit="%", values="field", sources=[Source(dataset="moon_shadow", read=polygons("*.SHP"))])       # mapped south of 80 S only; elsewhere there is no value

LIGHT = Layer(id="light", name="Light and dust", about="Sunlight, albedo, dust in the air, and permanent shadow", functions=[SUNLIGHT, ALBEDO, SCATTERING, DUST, SHADOW])
