"""The bodies the engine works with, one file each, all described by the same standard parts (body.py). Other parts of the engine ask a body for what they need: BODIES["mars"].shape.mean_km, BODIES["moon"].grid.cell_id(lat, lon), ... Bodies know nothing about downloads or layers; those refer to a body by its id.

Adding a body: copy a body file, fill in its parts from its sources, and add it to BODIES.
"""
from .body import Body, Shape, Coordinates, Grid, Environment, CELL_KM
from .earth import EARTH
from .moon import MOON
from .mars import MARS


BODIES = {body.id: body for body in [EARTH, MOON, MARS]}
