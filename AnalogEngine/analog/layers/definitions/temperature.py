"""Temperature of the air and of the ground surface, in degrees C whatever unit a source uses. Air temperature only exists where there is an atmosphere; surface temperature compares across every body."""
from ..layer import Layer, Function, Source
from ..readers import worldclim_bio


AIR = Function(id="air", name="Air temperature (2 m above ground)", unit="C", values="field", sources=[Source(dataset="worldclim", read=worldclim_bio(mean=1, max=5, min=6, range=7)), Source(dataset="mars_climate"), Source(dataset="mars_climate_all"), Source(dataset="mars_emars")])
SURFACE = Function(id="surface", name="Surface temperature", unit="C", values="field", sources=[Source(dataset="modis_lst"), Source(dataset="modis_lst_all"), Source(dataset="moon_temperature"), Source(dataset="mars_climate"), Source(dataset="mars_climate_all"), Source(dataset="mars_emars")])

TEMPERATURE = Layer(id="temperature", name="Temperature", about="Air and ground surface temperature", functions=[AIR, SURFACE])
