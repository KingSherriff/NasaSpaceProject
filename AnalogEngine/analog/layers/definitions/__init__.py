"""The layers every body can have, one file each, written in the standard of layer.py: the layer, its functions and the sources that fill them.

Adding a layer: copy a layer file, name its functions and their sources, and add it to LAYERS.
"""
from .terrain import TERRAIN
from .temperature import TEMPERATURE
from .water import WATER
from .land_cover import LAND_COVER
from .points import POINTS


LAYERS = {layer.id: layer for layer in [TERRAIN, TEMPERATURE, WATER, LAND_COVER, POINTS]}
