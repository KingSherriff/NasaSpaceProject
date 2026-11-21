"""Filters: rules that keep or exclude cells, one per line of a settings set's filters.toml (the engine hands the lines over). A rule tests one feature against a min and/or max, can be switched off, says what a cell without a value gets, and belongs to a group that other steps can ask for as a whole.

Filters only add columns: no cell is ever removed.
"""
import numpy as np
import pandas as pd
from dataclasses import dataclass
from .bodies import BODIES
from .layers.table import column, values


@dataclass(frozen=True)
class Filter:
    id: str
    feature: str            # layer.function.statistic
    min: float              # NaN for no bound
    max: float
    on: bool
    if_missing: str         # pass or fail
    group: str
    note: str

    def bounds(self):
        """The rule in words, such as "<= 10" or "1 to 30"."""
        if np.isnan(self.min):
            return f"<= {self.max:g}"
        return f">= {self.min:g}" if np.isnan(self.max) else f"{self.min:g} to {self.max:g}"

    def test(self, table):
        """Whether each cell passes, and whether the table has the feature at all."""
        value = values(table, self.feature)
        if value is None:
            return pd.Series(self.if_missing == "pass", index=table.index), False
        passes = pd.Series(True, index=table.index)
        if not np.isnan(self.min):
            passes &= value >= self.min
        if not np.isnan(self.max):
            passes &= value <= self.max
        return passes.where(value.notna(), self.if_missing == "pass"), True


def load(lines, body_id):
    """The filters of a body from the lines of a filters.toml, checked; none if it has none."""
    if unknown := sorted({line["body"] for line in lines} - set(BODIES)):
        raise ValueError(f"filters.toml: filters on unknown bodies {', '.join(unknown)}")
    lines = [line for line in lines if line["body"] == body_id]
    ids = [line["id"] for line in lines]
    if repeated := sorted({id for id in ids if ids.count(id) > 1}):
        raise ValueError(f"filters.toml: more than one {body_id} filter called {', '.join(repeated)}")
    filters = []
    for line in lines:
        column(line["feature"])                                 # raises for an unknown layer or function
        low, high = float(line.get("min", np.nan)), float(line.get("max", np.nan))
        if low > high or np.isnan(low) and np.isnan(high) or not isinstance(line["on"], bool) or line["if_missing"] not in ("pass", "fail"):
            raise ValueError(f"filters.toml, {body_id} filter {line['id']}: needs min and/or max with min <= max, on true or false, and if_missing pass or fail")
        filters.append(Filter(id=line["id"], feature=line["feature"], min=low, max=high, on=line["on"], if_missing=line["if_missing"], group=line.get("group", ""), note=line.get("note", "")))
    return filters


def apply(table, filters):
    """pass_<id> for every filter that is on, passes_all, and excluded_by (the ids a cell fails, comma-separated), for every cell of the table. Also the ids of filters whose feature the table has no column for."""
    results, no_data = pd.DataFrame(index=table.index), []
    for rule in filters:
        if rule.on:
            results[f"pass_{rule.id}"], has_feature = rule.test(table)
            no_data += [] if has_feature else [rule.id]
    checks = [name for name in results if name.startswith("pass_")]
    results["passes_all"] = results[checks].all(axis=1)
    excluded = np.full(len(results), "", dtype=object)
    for name in checks:
        excluded = excluded + np.where(results[name], "", name[5:] + ", ").astype(object)
    results["excluded_by"] = pd.Series(excluded, index=results.index).str.rstrip(", ")
    return results, no_data


def passed(results, filters, groups=(), ids=()):
    """Cells that pass every filter that is on and is in one of groups or ids."""
    chosen = [f"pass_{rule.id}" for rule in filters if rule.on and (rule.group in groups or rule.id in ids)]
    return results[chosen].all(axis=1)
