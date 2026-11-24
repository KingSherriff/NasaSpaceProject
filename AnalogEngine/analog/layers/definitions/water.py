"""Water: how much falls, is in the air, or is in the ground, as liquid or as ice."""
from ..layer import Layer, Function, Source
from ..readers import worldclim_bio, worldclim_monthly, raster, odyssey_element


PRECIPITATION = Function(id="precipitation", name="Precipitation", unit="mm", values="field", sources=[Source(dataset="worldclim", read=worldclim_bio(total=12, max=13, min=14))])     # total over a year; max and min: wettest and driest month
VAPOUR = Function(id="vapour", name="Water vapour pressure", unit="kPa", values="field", sources=[Source(dataset="vapr", read=worldclim_monthly("vapr"))])        # statistics over the twelve monthly means
PERMAFROST = Function(id="permafrost", name="Permafrost probability", unit="%", values="field", sources=[Source(dataset="permafrost", read=raster("*PERPROB*.tif", scale=100))])        # modelled north of 25 N and on ice-free Antarctic ground only; elsewhere there is no value, which is not the same as none
HYDROGEN = Function(id="hydrogen", name="Water in the top metre (from hydrogen)", unit="wt%", values="field", sources=[Source(dataset="mars_composition", read=odyssey_element("h2o")), Source(dataset="moon_neutrons")])      # Mars: gamma rays, 5 degree bins, none at the poles; the neutron counts of the Moon are along the orbit and need binning first
ICE_FAVORABILITY = Function(id="ice_favorability", name="Ice favorability index", unit="", values="field", sources=[Source(dataset="moon_ice_favorability", read=raster("Moon_IceFavorabilityIndex*.tif"))])       # 0 to 1, near both poles of the Moon only

WATER = Layer(id="water", name="Water", about="Precipitation, humidity, frozen ground and water in the ground", functions=[PRECIPITATION, VAPOUR, PERMAFROST, HYDROGEN, ICE_FAVORABILITY])
