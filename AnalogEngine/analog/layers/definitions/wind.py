"""Wind near the ground, in m/s. Only where there is air: Earth and Mars."""
from ..layer import Layer, Function, Source
from ..readers import worldclim_monthly, reanalysis_wind


# Statistics over time come first, as for temperature, and the time samples differ: WorldClim has twelve monthly means, the Mars reanalysis a value every two hours at its lowest level. A maximum is therefore the windiest month on Earth and the strongest two hours on Mars.
SPEED = Function(id="speed", name="Wind speed (near the ground)", unit="m/s", values="field", sources=[Source(dataset="worldclim_wind", read=worldclim_monthly("wind")), Source(dataset="mars_climate", read=reanalysis_wind()), Source(dataset="mars_climate_all", read=reanalysis_wind())])

WIND = Layer(id="wind", name="Wind", about="How hard the wind blows near the ground", functions=[SPEED])
