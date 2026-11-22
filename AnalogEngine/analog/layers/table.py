"""Reading a body's table by meaning, for the parts that use it (filters, compare, experiments). They name what they use as layer.function.statistic, such as terrain.slope.p90, or with a statistic over time first, temperature.air.max.p90 (the warmest month's maximum, p90 within the cell). They never name a source.

A feature whose function had no source when the table was built has no column; values() then gives None and the caller says so instead of failing.
"""
import numpy as np
import pandas as pd
from . import LAYERS


def column(feature):
    """The table column of a feature: terrain.slope.p90 → terrain_slope_p90. The layer and function have to exist."""
    layer, function, *statistic = feature.split(".")
    if layer not in LAYERS or function not in [f.id for f in LAYERS[layer].functions] or not statistic:
        raise KeyError(f"unknown feature {feature}: write it as layer.function.statistic, with a layer and function from analog.layers")
    return "_".join([layer, function, *statistic])


def values(table, feature):
    """A feature's values per cell, or None when the table has no column for it."""
    name = column(feature)
    return table[name] if name in table else None


def rank(values, among):
    """Percentile rank from 0 to 1 of every cell's value among the cells where among is true: the share of those cells with a value at or below it (ties share their average rank, like pandas rank(pct=True)). NaN stays NaN."""
    reference = values[among].dropna()
    ranks = pd.Series(np.searchsorted(np.sort(reference.to_numpy()), values.to_numpy(), side="right") / len(reference), index=values.index).where(values.notna())
    return ranks.mask(among & values.notna(), reference.rank(pct=True))
