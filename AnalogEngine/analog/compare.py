"""Comparisons between bodies: how alike their cells are. One TOML file per comparison in a settings set (settings/<set>/compare/terrain.toml, ...), every value in it a starting point to adjust; the engine hands each file's contents over.

A comparison puts the cells of its bodies into one space of features: each feature is transformed (log for features that span orders of magnitude), scaled so that every body counts equally whatever its number of cells, and weighted. The distance between two cells in that space says how alike they are, and similarity = exp(-distance) is 1 for identical cells. Every body is compared with every other, in both directions.

Results, per body, for each cell taking part and each other body: its likeness to that body (similarity at the mean distance of its nearest cells there) and its closest cell there. And for each reference site (analog.bodies.sites), its best matches on each other body, kept apart from each other, with each feature's value at the site and at the match and their difference in the comparison's scaled units (dz, + when the match is higher).
"""
import numpy as np
import pandas as pd
from dataclasses import dataclass
from scipy.spatial import cKDTree
from .bodies import BODIES
from .layers.table import column, values


@dataclass(frozen=True)
class Feature:
    feature: str            # layer.function.statistic
    transform: str          # log or none
    weight: float


@dataclass(frozen=True)
class Comparison:
    id: str
    name: str
    bodies: list            # body ids, each compared with every other
    filters: dict           # body id: filter groups (analog.filters) a cell of that body has to pass to take part
    neighbours: int
    matches: int
    match_separation_km: float
    features: list          # the features that are on


def load(id, settings):
    """A comparison from the contents of its TOML file, checked."""
    features = [Feature(feature=entry["feature"], transform=entry["transform"], weight=float(entry["weight"])) for entry in settings["features"] if entry.get("on", True)]
    for feature in features:
        column(feature.feature)
        if feature.transform not in ("log", "none") or feature.weight <= 0:
            raise ValueError(f"{id}.toml, {feature.feature}: transform has to be log or none and weight above 0")
    bodies, filters = list(dict.fromkeys(settings["bodies"])), settings.get("filters", {})
    if unknown := [body for body in [*bodies, *filters] if body not in BODIES]:
        raise ValueError(f"{id}.toml: unknown body {', '.join(unknown)}")
    if len(bodies) < 2:
        raise ValueError(f"{id}.toml: bodies needs at least two different bodies")
    return Comparison(id=id, name=settings["name"], bodies=bodies, filters=filters, neighbours=int(settings["neighbours"]), matches=int(settings["matches"]), match_separation_km=float(settings["match_separation_km"]), features=features)


def feature_space(comparison, tables, taking_part):
    """Every taking-part cell of every body as a point in the comparison's feature space: {body id: DataFrame indexed by cell_id}. A cell takes part when it has every feature and, for a body in taking_part, is marked there. Also the scale used (center and spread per feature, after the transform)."""
    raw = {}
    for body, table in tables.items():
        columns = {feature.feature: values(table, feature.feature) for feature in comparison.features}
        if missing := [name for name, column_values in columns.items() if column_values is None]:
            raise ValueError(f"the {body} table has no {', '.join(missing)}: build its layers with a source for them")
        points = pd.DataFrame(columns).dropna()
        if body in taking_part:
            points = points[taking_part[body].reindex(points.index, fill_value=False)]
        if points.empty:
            raise ValueError(f"no {body} cells take part: none has every feature and passes {', '.join(comparison.filters.get(body, [])) or 'its filters'}")
        for feature in comparison.features:
            if feature.transform == "log":
                points[feature.feature] = np.log1p(points[feature.feature])
        raw[body] = points
    means = np.array([points.to_numpy().mean(axis=0) for points in raw.values()])
    variances = np.array([points.to_numpy().var(axis=0) for points in raw.values()])
    center = means.mean(axis=0)
    spread = np.sqrt((variances + (means - center) ** 2).mean(axis=0))      # every body counts equally, whatever its number of cells
    weights = np.sqrt([feature.weight for feature in comparison.features])
    return {body: (points - center) / spread * weights for body, points in raw.items()}, center, spread


def best_matches(target, cells, body, comparison):
    """Cells of a body closest to one point of the feature space (a site's cell), best first, each at least match_separation_km from those before it on that body."""
    distance = np.linalg.norm(cells.to_numpy() - target.to_numpy(), axis=1)
    lat, lon = BODIES[body].grid.centers(cells.index.to_numpy())
    lat, lon, radius = np.radians(lat), np.radians(lon), BODIES[body].shape.mean_km
    picked = []
    for i in np.argsort(distance):
        apart = [2 * radius * np.arcsin(np.sqrt(np.sin((lat[j] - lat[i]) / 2) ** 2 + np.cos(lat[i]) * np.cos(lat[j]) * np.sin((lon[j] - lon[i]) / 2) ** 2)) for j in picked]
        if all(km >= comparison.match_separation_km for km in apart):
            picked.append(i)
            if len(picked) == comparison.matches:
                break
    return pd.DataFrame({"match_body": body, "rank": np.arange(1, len(picked) + 1), "match_cell_id": cells.index[picked], "match_lat": np.degrees(lat[picked]), "match_lon": np.degrees(lon[picked]), "distance": distance[picked], "similarity": np.exp(-distance[picked])})


def run(comparison, tables, taking_part, sites):
    """Compare every body with every other, both ways. tables maps the comparison's body ids to layer tables, taking_part marks the cells taking part (True or False per cell) for bodies with filters, sites maps body ids to their reference sites. Returns {<body>: table, "sites": table} and the scale."""
    space, center, spread = feature_space(comparison, tables, taking_part)
    results, site_rows = {body: pd.DataFrame(index=tables[body].index) for body in comparison.bodies}, []
    for body in comparison.bodies:
        cells, others = space[body], [other for other in comparison.bodies if other != body]
        for other in others:
            distance, nearest = cKDTree(space[other].to_numpy()).query(cells.to_numpy(), k=comparison.neighbours)
            distance, nearest = distance.reshape(len(cells), -1), nearest.reshape(len(cells), -1)
            results[body].loc[cells.index, f"{other}_distance"] = distance.mean(axis=1)
            results[body].loc[cells.index, f"{other}_like"] = np.exp(-distance.mean(axis=1))
            results[body].loc[cells.index, f"{other}_match"] = space[other].index[nearest[:, 0]]
            results[body].loc[cells.index, f"{other}_match_similarity"] = np.exp(-distance[:, 0])

        for site in sites.get(body, pd.DataFrame()).itertuples():
            for other in others if site.cell_id in cells.index else []:
                matches = best_matches(cells.loc[site.cell_id], space[other], other, comparison)
                matches = pd.concat([pd.DataFrame({"site_body": body, "site": site.name, "site_lat": site.lat, "site_lon": site.lon, "site_cell_id": site.cell_id}, index=matches.index), matches], axis=1)
                for feature in comparison.features:                     # what each match is like, and how far it is from the site on each feature
                    name = column(feature.feature)
                    matches[f"site_{name}"] = tables[body].at[site.cell_id, name]
                    matches[f"match_{name}"] = tables[other].loc[matches.match_cell_id, name].to_numpy()
                    matches[f"dz_{name}"] = space[other].loc[matches.match_cell_id, feature.feature].to_numpy() - cells.at[site.cell_id, feature.feature]
                site_rows.append(matches)
    results["sites"] = pd.concat(site_rows, ignore_index=True) if site_rows else pd.DataFrame()
    return results, center, spread
