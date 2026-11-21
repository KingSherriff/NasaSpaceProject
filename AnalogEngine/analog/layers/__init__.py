"""What is measured per cell of a body. The layers themselves are definitions (definitions/, one file per layer); the rest is how they are made:

    layer.py      the standard every definition is written in (Layer, Function, Source, the statistics)
    readers.py    downloads → values with positions
    methods.py    values → statistics per cell
    table.py      reading a body's table by meaning (terrain.slope.p90), for the parts that use it

The engine (analog.engine) builds them into one table per body.
"""
from .layer import Layer, Function, Source, FIELD_STATS, POINT_STATS
from .definitions import LAYERS
