"""Comparisons between Earth and other bodies: how alike their cells are. One TOML file per comparison in a settings set (settings/<set>/compare/terrain.toml, ...), every value in it a starting point to adjust; the engine hands each file's contents over.

A comparison puts the cells of Earth and of each other body into one space of features: each feature is transformed (log for features that span orders of magnitude), scaled so that every body counts equally whatever its number of cells, and weighted. The distance between two cells in that space says how alike they are, and similarity = exp(-distance) is 1 for identical cells.

Results: for each Earth cell taking part, its likeness to each body (similarity at the mean distance of its nearest cells there) and its closest cell there; for each cell of the other bodies, its closest Earth cell; and for each reference site of the other bodies (analog.bodies.sites), its best Earth matches, kept apart from each other, with each feature's value at the site and at the match and their difference in the comparison's scaled units (dz, + when the match is higher).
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
    bodies: list            # body ids compared with Earth
    earth_filters: list     # filter groups an Earth cell has to pass to take part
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
    if unknown := [body for body in settings["bodies"] if body not in BODIES]:
        raise ValueError(f"{id}.toml: unknown body {', '.join(unknown)}")
    return Comparison(id=id, name=settings["name"], bodies=settings["bodies"], earth_filters=settings["earth_filters"], neighbours=int(settings["neighbours"]), matches=int(settings["matches"]), match_separation_km=float(settings["match_separation_km"]), features=features)


def feature_space(comparison, tables, earth_cells):
    """Every taking-part cell of every body as a point in the comparison's feature space: {body id: DataFrame indexed by cell_id}. Also the scale used (center and spread per feature, after the transform)."""
    raw = {}
    for body, table in tables.items():
        columns = {feature.feature: values(table, feature.feature) for feature in comparison.features}
        if missing := [name for name, column_values in columns.items() if column_values is None]:
            raise ValueError(f"the {body} table has no {', '.join(missing)}: build its layers with a source for them")
        points = pd.DataFrame(columns).dropna()
        if body == "earth":
            points = points[earth_cells.reindex(points.index, fill_value=False)]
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


def best_matches(target, earth, comparison):
    """Earth cells closest to one point of the feature space (a site's cell), best first, each at least match_separation_km from those before it."""
    distance = np.linalg.norm(earth.to_numpy() - target.to_numpy(), axis=1)
    lat, lon = BODIES["earth"].grid.centers(earth.index.to_numpy())
    lat, lon, radius = np.radians(lat), np.radians(lon), BODIES["earth"].shape.mean_km
    picked = []
    for i in np.argsort(distance):
        apart = [2 * radius * np.arcsin(np.sqrt(np.sin((lat[j] - lat[i]) / 2) ** 2 + np.cos(lat[i]) * np.cos(lat[j]) * np.sin((lon[j] - lon[i]) / 2) ** 2)) for j in picked]
        if all(km >= comparison.match_separation_km for km in apart):
            picked.append(i)
            if len(picked) == comparison.matches:
                break
    return pd.DataFrame({"rank": np.arange(1, len(picked) + 1), "earth_cell_id": earth.index[picked], "earth_lat": np.degrees(lat[picked]), "earth_lon": np.degrees(lon[picked]), "distance": distance[picked], "similarity": np.exp(-distance[picked])})


def run(comparison, tables, earth_cells, sites):
    """Compare Earth with each body. tables maps body ids (Earth included) to layer tables, earth_cells marks the Earth cells taking part, sites maps body ids to their reference sites. Returns {"earth": table, <body>: table, "sites": table} and the scale."""
    space, center, spread = feature_space(comparison, tables, earth_cells)
    earth = space["earth"]
    earth_results = pd.DataFrame(index=tables["earth"].index)
    results, site_rows = {}, []
    for body in comparison.bodies:
        distance, nearest = cKDTree(space[body].to_numpy()).query(earth.to_numpy(), k=comparison.neighbours)
        earth_results.loc[earth.index, f"{body}_distance"] = distance.mean(axis=1)
        earth_results.loc[earth.index, f"{body}_like"] = np.exp(-distance.mean(axis=1))
        earth_results.loc[earth.index, f"{body}_match"] = space[body].index[nearest[:, 0]]

        distance, nearest = cKDTree(earth.to_numpy()).query(space[body].to_numpy())
        body_results = pd.DataFrame(index=tables[body].index)
        body_results.loc[space[body].index, "earth_match"] = earth.index[nearest]
        body_results.loc[space[body].index, "earth_distance"] = distance
        body_results.loc[space[body].index, "earth_like"] = np.exp(-distance)
        results[body] = body_results

        for site in sites.get(body, pd.DataFrame()).itertuples():
            if site.cell_id in space[body].index:
                matches = best_matches(space[body].loc[site.cell_id], earth, comparison)
                matches = matches.assign(body=body, site=site.name, site_lat=site.lat, site_lon=site.lon, site_cell_id=site.cell_id)
                for feature in comparison.features:                     # what each match is like, and how far it is from the site on each feature
                    name = column(feature.feature)
                    matches[f"site_{name}"] = tables[body].at[site.cell_id, name]
                    matches[f"earth_{name}"] = tables["earth"].loc[matches.earth_cell_id, name].to_numpy()
                    matches[f"dz_{name}"] = space["earth"].loc[matches.earth_cell_id, feature.feature].to_numpy() - space[body].at[site.cell_id, feature.feature]
                site_rows.append(matches)
    results["earth"] = earth_results
    results["sites"] = pd.concat(site_rows, ignore_index=True) if site_rows else pd.DataFrame()
    return results, center, spread
