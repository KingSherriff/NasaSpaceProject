"""The layers every body can have, one file each, written in the standard of layer.py: the layer, its functions and the sources that fill them.

Adding a layer: copy a layer file, name its functions and their sources, and add it to LAYERS.
"""
from .terrain import TERRAIN
from .temperature import TEMPERATURE
from .water import WATER
from .land_cover import LAND_COVER
from .points import POINTS
from .wind import WIND
from .light import LIGHT
from .surface import SURFACE
from .geology import GEOLOGY
from .interior import INTERIOR
from .composition import COMPOSITION
from .access import ACCESS


LAYERS = {layer.id: layer for layer in [TERRAIN, TEMPERATURE, WATER, WIND, LIGHT, SURFACE, COMPOSITION, GEOLOGY, INTERIOR, LAND_COVER, POINTS, ACCESS]}
