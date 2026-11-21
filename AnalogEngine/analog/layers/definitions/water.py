"""Water: how much falls, is in the air, or is in the ground."""
from ..layer import Layer, Function, Source
from ..readers import worldclim_bio


PRECIPITATION = Function(id="precipitation", name="Precipitation", unit="mm", values="field", sources=[Source(dataset="worldclim", read=worldclim_bio(total=12, max=13, min=14))])     # total over a year; max and min: wettest and driest month

WATER = Layer(id="water", name="Water", about="Precipitation", functions=[PRECIPITATION])
