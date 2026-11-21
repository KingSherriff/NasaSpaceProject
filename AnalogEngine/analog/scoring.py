"""Applications: how well cells of a body suit an activity as an analog of another body (an Earth cell as a Moon analog for cave exploration, a Moon cell as a Mars analog, ...). One TOML file per application in a settings set (settings/<set>/scoring/cave.toml, ...), every value in it a starting point to adjust; the engine hands each file's contents over. search names the bodies whose cells are scored; each profile belongs to the body the analog is for, and a cell is scored against the profiles of every body but its own.

Three questions, in order:
    gate      is the activity possible here at all? Filters the cell has to pass (analog.filters ids or groups) and conditions on features. Cells outside score 0.
    site      the gate plus stricter filters and conditions: these cells get a label.
    profile   per body, how close the cell is to what an analog of that body looks like: score = 1 - weighted RMS of the differences from the targets, counting only the direction that matters (max: only too high is bad, min: only too low is bad, eq: both).
The label is the body with the higher score, or both when the scores are within margin; quality is the higher score, for ranking cells within a label.

Filters are the scored body's own (analog.filters); a filter group or id that body does not have asks nothing of it. Features are named layer.function.statistic (analog.layers.table) or compare.<comparison>.<column> (results of analog.compare for the scored body), and used as value, fraction (value / 100), percentile (rank among the reference cells of the scored body) or proximity (1 within near km, falling to 0 at far km). A feature the scored body has no data for is reported; gate and site conditions on it are not met.
"""
import numpy as np
import pandas as pd
from dataclasses import dataclass
from .bodies import BODIES
from .filters import passed
from .layers.table import column, values, rank


USES = ("value", "fraction", "percentile", "proximity")
DIRECTIONS = ("max", "min", "eq")


@dataclass(frozen=True)
class Condition:
    feature: str
    min: float = np.nan     # NaN for no bound
    max: float = np.nan


@dataclass(frozen=True)
class Target:
    body: str
    feature: str
    use: str                # value, fraction, percentile or proximity
    target: float
    weight: float
    direction: str          # max, min or eq
    near: float = np.nan    # proximity only: km where it is still 1
    far: float = np.nan     # proximity only: km where it reaches 0


@dataclass(frozen=True)
class Application:
    id: str
    name: str
    search: list                # body ids whose cells are scored
    margin: float
    reference_filters: list     # percentiles rank among the scored body's cells passing these filters
    gate_filters: list
    gate: list                  # Conditions
    site_filters: list
    site: list                  # Conditions
    profiles: list              # Targets that are on


def check_feature(feature):
    """Raise for a feature that is neither a layer feature nor compare.<comparison>.<column>."""
    if not feature.startswith("compare."):
        column(feature)
    elif len(feature.split(".")) != 3:
        raise KeyError(f"write a comparison result as compare.<comparison>.<column>, not {feature}")


def conditions(entries):
    return [Condition(feature=entry["feature"], min=float(entry.get("min", np.nan)), max=float(entry.get("max", np.nan))) for entry in entries]


def load(id, settings):
    """An application from the contents of its TOML file, checked."""
    profiles = [Target(body=entry["body"], feature=entry["feature"], use=entry["as"], target=float(entry["target"]), weight=float(entry["weight"]), direction=entry["direction"], near=float(entry.get("near", np.nan)), far=float(entry.get("far", np.nan))) for entry in settings["profiles"] if entry.get("on", True)]
    application = Application(id=id, name=settings["name"], search=list(dict.fromkeys(settings["search"])), margin=float(settings["margin"]), reference_filters=settings["reference_filters"], gate_filters=settings.get("gate_filters", []), gate=conditions(settings.get("gate", [])), site_filters=settings.get("site_filters", []), site=conditions(settings.get("site", [])), profiles=profiles)
    if unknown := [body for body in application.search + [target.body for target in profiles] if body not in BODIES]:
        raise ValueError(f"{id}.toml: unknown body {', '.join(sorted(set(unknown)))}")
    for condition in application.gate + application.site:
        check_feature(condition.feature)
    for target in profiles:
        check_feature(target.feature)
        if target.use not in USES or target.direction not in DIRECTIONS or target.weight <= 0 or target.use == "proximity" and not target.far > target.near:
            raise ValueError(f"{id}.toml, {target.body} {target.feature}: as is one of {', '.join(USES)}, direction one of {', '.join(DIRECTIONS)}, weight above 0, and proximity needs near < far")
    return application


def feature_values(feature, table, compared):
    """A feature's values per cell from the scored body's layer table or its comparison results, or None when there are none."""
    if feature.startswith("compare."):
        _, comparison, name = feature.split(".")
        results = compared.get(comparison)
        return results[name].reindex(table.index) if results is not None and name in results else None
    return values(table, feature)


def meets(conditions, table, compared):
    """Cells meeting every condition; a cell without a value does not. Also the features that had no values at all."""
    ok, no_data = pd.Series(True, index=table.index), []
    for condition in conditions:
        value = feature_values(condition.feature, table, compared)
        if value is None:
            no_data.append(condition.feature)
            ok[:] = False
            continue
        if not np.isnan(condition.min):
            ok &= value >= condition.min
        if not np.isnan(condition.max):
            ok &= value <= condition.max
    return ok, no_data


def prepared(target, table, compared, reference):
    """A profile feature's values, used as the target says; NaN where a cell has none."""
    value = feature_values(target.feature, table, compared)
    if value is None:
        return pd.Series(np.nan, index=table.index)
    if target.use == "fraction":
        return value / 100
    if target.use == "percentile":
        return rank(value, reference)
    if target.use == "proximity":
        return (1 - (value - target.near) / (target.far - target.near)).clip(0, 1)
    return value


def score(targets, table, compared, reference, gate):
    """1 - weighted RMS of the differences from the targets, only in the directions that matter, over the features a cell has; 0 outside the gate."""
    weights = np.array([target.weight for target in targets])
    values = np.column_stack([prepared(target, table, compared, reference).to_numpy() for target in targets])
    difference = values - np.array([target.target for target in targets])
    for j, target in enumerate(targets):
        if target.direction == "max":
            difference[:, j] = np.maximum(difference[:, j], 0)
        elif target.direction == "min":
            difference[:, j] = np.minimum(difference[:, j], 0)
    with np.errstate(invalid="ignore", divide="ignore"):
        distance = np.sqrt(np.nansum(weights * difference ** 2, axis=1) / (~np.isnan(values) * weights).sum(axis=1))
    return pd.Series(np.where(gate, 1 - distance, 0.0), index=table.index)


def targets(application, body):
    """The bodies a cell of body is scored as an analog of: every body with a profile but its own."""
    return list(dict.fromkeys(target.body for target in application.profiles if target.body != body))


def run(application, body, table, filter_results, filters, compared):
    """score_<body> for each body a cell of body is scored as an analog of, label (one of them, both, or empty outside the sites) and quality, for every cell of body. table is its layer table, filter_results and filters its own, compared its results of each comparison. Also the features that had no data."""
    reference = passed(filter_results, filters, groups=application.reference_filters, ids=application.reference_filters)
    gate_met, gate_missing = meets(application.gate, table, compared)
    gate = passed(filter_results, filters, groups=application.gate_filters, ids=application.gate_filters) & gate_met
    site_met, site_missing = meets(application.site, table, compared)
    site = gate & passed(filter_results, filters, groups=application.site_filters, ids=application.site_filters) & site_met

    results = pd.DataFrame(index=table.index)
    bodies = targets(application, body)
    for other in bodies:
        results[f"score_{other}"] = score([target for target in application.profiles if target.body == other], table, compared, reference, gate)
    scores = results[[f"score_{other}" for other in bodies]].to_numpy()
    best = scores.max(axis=1)
    close = (best[:, None] - scores) < application.margin                     # bodies within margin of the best score
    label = np.where(close.sum(axis=1) > 1, "both", np.array(bodies)[scores.argmax(axis=1)])
    results["label"] = np.where(site, label, "")
    results["quality"] = np.where(site, best, 0.0)
    missing = gate_missing + site_missing + [target.feature for target in application.profiles if target.body in bodies and feature_values(target.feature, table, compared) is None]
    return results, sorted(set(missing))
