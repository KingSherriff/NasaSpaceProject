"""Experiments: how well cells of a body suit a use (testing a rover, a spacewalk, exploring a cave) as an analog of another body. An experiment is one TOML file in a settings set (settings/<set>/experiments/<id>.toml), written with factors from the set's factors.toml; the engine hands both over.

A factor says once, for every experiment, what an idea such as "dry" means: which measurement it is, how the measurement is read, and which way is better. One line each in factors.toml:
    id          the name experiments use
    feature     the measurement: layer.function.statistic (analog.layers.table) or compare.<comparison>.<column> (a result of analog.compare for the cell's body). {target} in it stands for the body the cell is an analog of, as in compare.terrain.{target}_like
    read        how a measurement becomes the number compared with a level, one of READS: value (as it is), fraction (value / 100), percentile (rank from 0 to 1 among the scored body's rank_among cells) or proximity (1 within near km, falling to 0 at far km)
    better      lower (only too high counts against a cell), higher (only too low does) or equal (both do)
    near, far   proximity only
    note        anything else

An experiment:
    name, about
    search        bodies whose cells are scored. A cell is scored as an analog of every body the prefer lines name but its own
    combine       how a site's differences from the levels become one score, one of COMBINES: rms (the default), mean or worst
    margin        the two best scores closer than this: the label is both
    rank_among    filters (analog.filters ids or groups) of the scored body: percentile ranks are among its cells passing them
    exclude       filters (ids or groups) a cell has to pass
    require       conditions a cell has to meet, one per line: factor, and min and/or max in the measurement's own unit (target as well for a factor with {target}); note for the why
    prefer        what an analog of a body looks like, one per line: target (that body), factor, weight, on, note for the why, and the level the factor should be at, given in one of four ways:
                      level           a number as the factor reads it: a rank for percentile, 0 to 1 for fraction and proximity
                      value, source   a measurement in the feature's unit, and where it comes from
                      target_site     the measurement at this site of the target body (a name in data/sites.csv)
                      target_cells    a statistic of the measurement over the target body's cells: mean, median, min, max or p<number>
                  A measurement given in the last three ways is read like the cells' own: with percentile, a temperature becomes the rank it would have among the scored body's cells.
    check_sites   names of known sites (data/sites.csv) on the searched bodies, which should come out well

Cells that pass exclude, meet require and have a value for at least one preferred factor are the experiment's sites. A site gets, per target body, score = 1 - its differences from the levels put together as combine says, over the factors it has a value for and counting only the direction that matters; a label, the body with the best score, or both; and quality, the best score, for ranking sites within a label. Other cells score 0 and have no label.

Every step is kept per cell beside the outcome, so a score can be taken apart: pass_exclude, meet_<factor> for each requirement, and for each preference read_<body>_<factor> (the factor as read) and part_<body>_<factor> (its difference from the level, 0 where the level is met), for every cell that has the measurement, site or not. The levels and weights are in the experiment's record. A score is COMBINES[combine] of the parts and the weights, and nothing else.

Filters are the scored body's own; a filter id or group that body does not have asks nothing of it. New data needs nothing here: a factor names its feature, whatever layer it is in, and a new way of reading is one more entry in READS. A feature a body has no data for is reported and left out of its scores; a condition on it is not met.
"""
import re
import numpy as np
import pandas as pd
from dataclasses import dataclass
from .bodies import BODIES
from .filters import passed
from .layers.table import column, values, rank


BETTER = ("lower", "higher", "equal")
LEVELS = ("level", "value", "target_site", "target_cells")      # the ways a prefer line gives its level
CELL_STATISTICS = ("mean", "median", "min", "max")              # for target_cells, besides p<number>


# ----------------------------------------------------------------------------- ways of putting differences together
# Each gets the parts (cells x preferences: the difference from each level, NaN where a cell has no value) and the weights, and gives how far each cell is from the levels as one number: 0 at every level, larger further away. The score is 1 minus it.

def combine_rms(parts, weights):
    """Weighted root mean square: large differences count more than several small ones."""
    return np.sqrt(np.nansum(weights * parts ** 2, axis=1) / (~np.isnan(parts) * weights).sum(axis=1))


def combine_mean(parts, weights):
    """Weighted mean of the differences: each counts in proportion to its size."""
    return np.nansum(weights * np.abs(parts), axis=1) / (~np.isnan(parts) * weights).sum(axis=1)


def combine_worst(parts, weights):
    """The largest difference alone, whatever the weights: a site is as good as its worst factor."""
    return np.where(np.isnan(parts).all(axis=1), np.nan, np.nanmax(np.abs(np.where(np.isnan(parts), 0, parts)), axis=1))


COMBINES = {"rms": combine_rms, "mean": combine_mean, "worst": combine_worst}


# ----------------------------------------------------------------------------- ways of reading a measurement
# Each gets the factor, what to read (the cells' column, or one number for a level) and the cells' column with the rank_among cells marked.

def as_value(factor, x, cells, among):
    return x


def as_fraction(factor, x, cells, among):
    return x / 100


def as_percentile(factor, x, cells, among):
    if np.ndim(x):
        return rank(x, among)
    reference = np.sort(cells[among].dropna().to_numpy())
    return np.searchsorted(reference, x, side="right") / len(reference)


def as_proximity(factor, x, cells, among):
    return np.clip(1 - (x - factor.near) / (factor.far - factor.near), 0, 1)


READS = {"value": as_value, "fraction": as_fraction, "percentile": as_percentile, "proximity": as_proximity}


# ----------------------------------------------------------------------------- the standard

@dataclass(frozen=True)
class Factor:
    id: str
    feature: str
    read: str
    better: str
    near: float = np.nan
    far: float = np.nan
    note: str = ""


@dataclass(frozen=True)
class Requirement:
    factor: Factor
    min: float = np.nan     # NaN for no bound
    max: float = np.nan
    target: str = ""
    note: str = ""


@dataclass(frozen=True)
class Preference:
    target: str
    factor: Factor
    weight: float
    level: float = np.nan   # one of level, value, target_site and target_cells is given
    value: float = np.nan
    source: str = ""
    target_site: str = ""
    target_cells: str = ""
    note: str = ""


@dataclass(frozen=True)
class Experiment:
    id: str
    name: str
    about: str
    search: list
    combine: str
    margin: float
    rank_among: list
    exclude: list
    require: list           # Requirements
    prefer: list            # Preferences that are on
    check_sites: list


# ----------------------------------------------------------------------------- loading, strictly: a misspelt key or name stops the run

def keys(entry, needed, optional, where):
    """Raise unless entry has every needed key and no key besides needed and optional."""
    if missing := [key for key in needed if key not in entry]:
        raise ValueError(f"{where}: no {', '.join(missing)}")
    if unknown := sorted(set(entry) - set(needed) - set(optional)):
        raise ValueError(f"{where}: unknown key {', '.join(unknown)}; the keys are {', '.join([*needed, *optional])}")


def check_feature(feature):
    """Raise for a feature that is neither a layer feature nor compare.<comparison>.<column>."""
    if not feature.startswith("compare."):
        column(feature)
    elif len(feature.split(".")) != 3:
        raise KeyError(f"write a comparison result as compare.<comparison>.<column>, not {feature}")


def load_factors(lines):
    """The factors of a factors.toml, checked, as {id: Factor}."""
    factors = {}
    for line in lines:
        where = f"factors.toml, {line.get('id', 'a factor without id')}"
        keys(line, ("id", "feature", "read", "better"), ("near", "far", "note"), where)
        factor = Factor(id=line["id"], feature=line["feature"], read=line["read"], better=line["better"], near=float(line.get("near", np.nan)), far=float(line.get("far", np.nan)), note=line.get("note", ""))
        check_feature(factor.feature)
        if factor.id in factors or factor.read not in READS or factor.better not in BETTER or factor.read == "proximity" and not factor.far > factor.near:
            raise ValueError(f"{where}: an id is used once, read is one of {', '.join(READS)}, better one of {', '.join(BETTER)}, and proximity needs near < far")
        factors[factor.id] = factor
    return factors


def load(id, settings, factors):
    """An experiment from the contents of its TOML file and the set's factors, checked. Every line carries its factor in full, so the experiment saved with its results says everything that made them."""
    keys(settings, ("name", "search", "margin", "prefer"), ("about", "combine", "rank_among", "exclude", "require", "check_sites"), f"{id}.toml")
    require, prefer = [], []
    for kind, lines in (("require", settings.get("require", [])), ("prefer", settings["prefer"])):
        for line in lines:
            where = f"{id}.toml, " + " ".join(str(part) for part in (kind, line.get("target"), line.get("factor")) if part)
            keys(line, ("factor",) if kind == "require" else ("target", "factor", "weight"), ("min", "max", "target", "note") if kind == "require" else ("on", "source", "note", *LEVELS), where)
            if line["factor"] not in factors:
                raise ValueError(f"{where}: factors.toml has no factor called {line['factor']}; it has {', '.join(factors)}")
            factor, target = factors[line["factor"]], line.get("target", "")
            if target and target not in BODIES or "{target}" in factor.feature and not target:
                raise ValueError(f"{where}: target is a body ({', '.join(BODIES)}), and {factor.id} needs one")
            if kind == "require":
                if "min" not in line and "max" not in line:
                    raise ValueError(f"{where}: give min, max or both")
                require.append(Requirement(factor=factor, min=float(line.get("min", np.nan)), max=float(line.get("max", np.nan)), target=target, note=str(line.get("note", ""))))
                continue
            given = [way for way in LEVELS if way in line]
            cells = str(line.get("target_cells", "median"))
            if len(given) != 1 or float(line["weight"]) <= 0 or "value" in line and not str(line.get("source", "")).strip() or cells not in CELL_STATISTICS and not re.fullmatch(r"p\d+(\.\d+)?", cells):
                raise ValueError(f"{where}: weight is above 0 and the level is given in one way: level, value (with its source), target_site, or target_cells ({', '.join(CELL_STATISTICS)} or p<number>)")
            if line.get("on", True):
                prefer.append(Preference(target=target, factor=factor, weight=float(line["weight"]), level=float(line.get("level", np.nan)), value=float(line.get("value", np.nan)), source=str(line.get("source", "")), target_site=str(line.get("target_site", "")), target_cells=str(line.get("target_cells", "")), note=str(line.get("note", ""))))
    experiment = Experiment(id=id, name=settings["name"], about=settings.get("about", ""), search=list(dict.fromkeys(settings["search"])), combine=str(settings.get("combine", "rms")), margin=float(settings["margin"]), rank_among=list(settings.get("rank_among", [])), exclude=list(settings.get("exclude", [])), require=require, prefer=prefer, check_sites=list(settings.get("check_sites", [])))
    if unknown := [body for body in experiment.search if body not in BODIES]:
        raise ValueError(f"{id}.toml: search has unknown body {', '.join(unknown)}; the bodies are {', '.join(BODIES)}")
    if experiment.combine not in COMBINES:
        raise ValueError(f"{id}.toml: combine is one of {', '.join(COMBINES)}, not {experiment.combine}")
    named = [(line.target, line.factor.id) for line in prefer] + [("require " + line.target, line.factor.id) for line in require]
    if repeated := sorted({f"{factor} for {target}" for target, factor in named if named.count((target, factor)) > 1}):
        raise ValueError(f"{id}.toml: a factor is named once per body, as each gets its own result column; twice: {', '.join(repeated)}")
    return experiment


# ----------------------------------------------------------------------------- running

def feature_of(factor, target):
    """A factor's feature for cells scored as analogs of target."""
    return factor.feature.replace("{target}", target)


def measured(feature, body, tables, compared):
    """A feature's values per cell of a body, from its layer table or its comparison results; None when the body has none."""
    if body not in tables:
        return None
    if feature.startswith("compare."):
        _, comparison, name = feature.split(".")
        results = compared.get(comparison, {}).get(body)
        return results[name].reindex(tables[body].index) if results is not None and name in results else None
    return values(tables[body], feature)


def meets(requirements, body, tables, compared):
    """Cells of body meeting every requirement; a cell without a value does not. Also the features the body had no values for, and each requirement's own outcome as {column name: cells meeting it}."""
    ok, no_data, each = pd.Series(True, index=tables[body].index), [], {}
    for requirement in requirements:
        feature = feature_of(requirement.factor, requirement.target)
        value = measured(feature, body, tables, compared)
        met = pd.Series(False, index=ok.index)
        if value is None:
            no_data.append(feature)
        else:
            met = (value >= requirement.min if not np.isnan(requirement.min) else value.notna()) & (value <= requirement.max if not np.isnan(requirement.max) else value.notna())
        each["meet_" + "_".join(part for part in (requirement.factor.id, requirement.target) if part)] = met
        ok &= met
    return ok, no_data, each


def level_of(line, feature, cells, among, tables, compared, sites):
    """The level a preference asks for, as its factor reads it for the scored body's cells, and the measurement it came from (NaN for a level given directly). None when the target body has no value to take it from."""
    if not np.isnan(line.level):
        return line.level, np.nan
    measurement = line.value
    if np.isnan(measurement):
        there = measured(feature, line.target, tables, compared)
        if there is None:
            return None
        if line.target_site:
            places = sites.get(line.target, pd.DataFrame({"name": [], "cell_id": []}))
            if line.target_site not in set(places.name):
                raise ValueError(f"{BODIES[line.target].name} has no site called {line.target_site} in the sites file")
            measurement = float(there.get(places.cell_id[places.name == line.target_site].iloc[0], np.nan))
        else:
            there = there.dropna()
            measurement = np.nan if not len(there) else float(getattr(there, line.target_cells)()) if line.target_cells in CELL_STATISTICS else float(np.percentile(there, float(line.target_cells[1:])))
        if np.isnan(measurement):
            return None
    return float(READS[line.factor.read](line.factor, measurement, cells, among)), measurement


def differences(lines, readings, levels):
    """The parts of a score: how far each cell's reading is from each preference's level, counting only the direction that matters (cells x preferences). 0 where the level is met, NaN where the cell has no value."""
    parts = np.column_stack(readings) - np.array(levels)
    for j, line in enumerate(lines):
        if line.factor.better == "lower":
            parts[:, j] = np.maximum(parts[:, j], 0)
        elif line.factor.better == "higher":
            parts[:, j] = np.minimum(parts[:, j], 0)
    return parts


def score(parts, weights, sites, combine):
    """1 - the parts put together by one of COMBINES, over the factors a cell has a value for; 0 outside the sites."""
    with np.errstate(invalid="ignore", divide="ignore"):
        return np.where(sites, 1 - COMBINES[combine](parts, np.asarray(weights, dtype=float)), 0.0)


def targets(experiment, body):
    """The bodies a cell of body is scored as an analog of: every body the prefer lines name but its own."""
    return list(dict.fromkeys(line.target for line in experiment.prefer if line.target != body))


def run(experiment, body, tables, filter_results, filters, compared, sites):
    """Every step of an experiment for every cell of body: pass_exclude, meet_<factor> per requirement, read_<body>_<factor> and part_<body>_<factor> per preference, score_<body> for each body a cell is scored as an analog of, label (one of them, both, or empty outside the sites) and quality.

    tables maps body ids to layer tables (the searched body's, and the target bodies' for levels measured there), filter_results and filters are the searched body's own, compared maps comparison ids to {body id: results}, sites body ids to their sites (name, cell_id). Also returns what had no data, and what every preference came to: {target, factor, feature, weight, level, measured}.
    """
    among = passed(filter_results, filters, groups=experiment.rank_among, ids=experiment.rank_among)
    met, missing, each = meets(experiment.require, body, tables, compared)
    results = pd.DataFrame({"pass_exclude": passed(filter_results, filters, groups=experiment.exclude, ids=experiment.exclude), **each}, index=tables[body].index)
    site = results.pass_exclude & met

    levels, bodies = [], targets(experiment, body)
    for other in bodies:
        lines = [line for line in experiment.prefer if line.target == other]
        readings, at = [], []
        for line in lines:
            feature = feature_of(line.factor, other)
            cells = measured(feature, body, tables, compared)
            found = None if cells is None else level_of(line, feature, cells, among, tables, compared, sites)
            if found is None:
                missing.append(feature if cells is None else f"{feature} on {BODIES[other].name}")
            readings.append(pd.Series(np.nan, index=results.index) if found is None else READS[line.factor.read](line.factor, cells, cells, among))
            at.append(0.0 if found is None else found[0])
            levels.append({"target": other, "factor": line.factor.id, "feature": feature, "weight": line.weight, "level": None if found is None else found[0], "measured": None if found is None else found[1]})
        parts = differences(lines, readings, at)
        for j, line in enumerate(lines):
            results[f"read_{other}_{line.factor.id}"], results[f"part_{other}_{line.factor.id}"] = np.asarray(readings[j], dtype=float), parts[:, j]
        results[f"score_{other}"] = score(parts, [line.weight for line in lines], site, experiment.combine)
    scores = results[[f"score_{other}" for other in bodies]].to_numpy()
    scores = np.where(np.isnan(scores), -np.inf, scores)                      # no value for any factor of a body: no score as its analog
    best = scores.max(axis=1)
    site &= np.isfinite(best)
    with np.errstate(invalid="ignore"):
        close = (best[:, None] - scores) < experiment.margin                  # bodies within margin of the best score
    label = np.where(close.sum(axis=1) > 1, "both", np.array(bodies)[scores.argmax(axis=1)])
    results["label"] = np.where(site, label, "")
    results["quality"] = np.where(site, best, 0.0)
    return results, sorted(set(missing)), levels
