"""The bodies the engine works with, one file each, filling in the standard parts of body.py from their sources.

Adding a body: copy a body file, fill in its parts from its sources, and add it to BODIES.
"""
from .earth import EARTH
from .moon import MOON
from .mars import MARS


BODIES = {body.id: body for body in [EARTH, MOON, MARS]}
