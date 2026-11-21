"""The bodies the engine works with. The bodies themselves are definitions (definitions/, one file per body); the rest is how they are described and used:

    body.py    the standard every definition is written in (Shape, Coordinates, Grid, Environment)
    sites.py   named places on each body, read from the engine's data/sites.csv

Other parts of the engine ask a body for what they need: BODIES["mars"].shape.mean_km, BODIES["moon"].grid.cell_id(lat, lon), ... Bodies know nothing about downloads or layers; those refer to a body by its id.
"""
from .body import Body, Shape, Coordinates, Grid, Environment, CELL_KM
from .definitions import BODIES
