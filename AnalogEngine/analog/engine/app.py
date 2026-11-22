"""The app's data (AnalogApp/public/data/): a slim copy of a settings set's results, as JSON the app loads once. It is the engine's last step, so python -m analog.engine runs everything from the layers to the app, and npm run dev in AnalogApp/ shows it. A set loaded from a shared file is shown with python -m analog.engine app --settings <name>.

    analog.json    what the app shows: the settings set, every body with its grid and sources, the measurements, the comparisons and their features, the filters, the experiments, and the sites with their matches on the other bodies
    <body>.json.gz {"columns": {name: values}}: one value per cell of the body's grid, in cell_id order (row * ncols + col, row 0 at the north pole), null where there is none. Gzipped (Earth about 36 MB as plain JSON, 4 MB gzipped); the app unpacks it in the browser

Columns are named as in the results tables:
    <layer>_<function>_<statistic>                                   the measurements in MEASUREMENTS and every comparison's features
    filters_pass_<id>                                                1 or 0
    compare_<comparison>_<other>_like, _match, _match_similarity     _match is a cell_id on the other body
    experiment_<experiment>_label                                    0 = not a site, otherwise bit k for the k-th of the body's others (all bits: both)
    experiment_<experiment>_quality, _score_<other>
    experiment_<experiment>_pass_exclude, _meet_<factor>             the steps before the score, 1 or 0 for every cell
    experiment_<experiment>_read_<other>_<factor>, _part_<other>_<factor>   each preference as read and its difference from the level, for the experiment's sites (the results tables have them for every cell)
"""
import json
import gzip
import numpy as np
import pandas as pd
from datetime import datetime
from . import files
from ..bodies import BODIES, sites
from ..layers import LAYERS
from ..layers.table import column


FORMAT = "analog app 2"
MEASUREMENTS = {"temperature.air.mean.mean": "Avg. air temperature", "terrain.elevation.mean": "Avg. elevation"}       # the app's sliders, on every body that has them
STATISTICS = {"mean": "mean", "min": "minimum", "max": "maximum", "p05": "5th percentile", "p10": "10th percentile", "p50": "median", "p90": "90th percentile", "p95": "95th percentile", "range": "range", "relief": "relief (p95 - p05)", "hypsometry": "hypsometric integral", "distance": "distance", "count": "count"}
DIGITS = {"m": 1, "degrees": 2, "C": 1, "%": 1, "mm": 0, "Mg/ha": 1, "": 3}


def describe(feature, name=""):
    """Column, name, unit and decimals of a layer.function.statistic, for the app."""
    layer, function, *statistic = feature.split(".")
    found = next(f for f in LAYERS[layer].functions if f.id == function)
    unit = "" if statistic[-1] == "hypsometry" else "km" if statistic[-1] == "distance" else "" if statistic[-1] == "count" else found.unit
    return {"key": column(feature), "feature": feature, "name": name or f"{found.name}, {', '.join(STATISTICS.get(s, s) for s in statistic)}", "unit": unit, "digits": DIGITS.get(unit, 2)}


def listed(values, digits=None):
    """A column as a JSON list: rounded to digits (whole numbers for 0 or None), None where there is no value."""
    numbers = values.to_numpy(dtype="float64")
    numbers = np.round(numbers, digits or 0)
    return [None if x != x else x if digits else int(x) for x in numbers.tolist()]


def labels(text, others):
    """Labels as bits: 0 = not a site, bit k = the body's k-th other body, every bit = both."""
    bits = {other: 1 << k for k, other in enumerate(others)} | {"both": (1 << len(others)) - 1, "": 0}
    return [bits[label] for label in text.fillna("").tolist()]


def body_columns(body, table, made, shown):
    """Every column the app uses for one body, from its results table."""
    others, steps = [other for other in BODIES if other != body.id], made["steps"]
    table, columns = table.reindex(range(body.grid.size)), {}
    for feature in shown:
        if feature["key"] in table:
            columns[feature["key"]] = listed(table[feature["key"]], feature["digits"])
    for rule in steps["filters"].get(body.id, {}).get("filters", []):
        if f"filters_pass_{rule['id']}" in table:
            columns[f"filters_pass_{rule['id']}"] = listed(table[f"filters_pass_{rule['id']}"].astype("float64"))
    for comparison in steps["compare"]:
        for other in others:
            prefix = f"compare_{comparison}_{other}"
            if f"{prefix}_like" in table:
                columns[f"{prefix}_like"] = listed(table[f"{prefix}_like"], 3)
                columns[f"{prefix}_match"] = listed(table[f"{prefix}_match"])
                columns[f"{prefix}_match_similarity"] = listed(table[f"{prefix}_match_similarity"], 3)
    for experiment in steps["experiments"]:
        prefix = f"experiment_{experiment}"
        if f"{prefix}_label" in table:
            columns[f"{prefix}_label"] = labels(table[f"{prefix}_label"], others)
            columns[f"{prefix}_quality"] = listed(table[f"{prefix}_quality"], 2)
            for other in others:
                if f"{prefix}_score_{other}" in table:
                    columns[f"{prefix}_score_{other}"] = listed(table[f"{prefix}_score_{other}"], 2)
            site = table[f"{prefix}_label"].fillna("") != ""
            for name in table.columns:
                if name.startswith((f"{prefix}_pass_", f"{prefix}_meet_")):
                    columns[name] = listed(table[name].astype("float64"))
                elif name.startswith((f"{prefix}_read_", f"{prefix}_part_")):
                    columns[name] = listed(table[name].where(site), 3)
    return columns


def site_list(settings, folder, made, comparisons):
    """The shown sites of every body, each with its matches on the other bodies per comparison."""
    matches = pd.read_parquet(folder / "site_matches.parquet") if (folder / "site_matches.parquet").exists() else pd.DataFrame()
    out = []
    for body in made["bodies"]:
        for site in sites.load(files.sites_of(settings), body).itertuples():
            found = {}
            for comparison in comparisons:
                rows = matches[(matches.site_body == body) & (matches.site == site.name) & (matches.comparison == comparison["id"])] if len(matches) else matches
                found[comparison["id"]] = {other: [{"rank": int(m["rank"]), "cell": int(m.match_cell_id), "similarity": round(float(m.similarity), 3), "dz": [None if pd.isna(m[f"dz_{f['key']}"]) else round(float(m[f"dz_{f['key']}"]), 2) for f in comparison["features"]]} for _, m in group.sort_values("rank").iterrows()] for other, group in rows.groupby("match_body")}
            out.append({"body": body, "name": site.name, "lat": round(float(site.lat), 4), "lon": round(float(site.lon), 4), "cell": int(site.cell_id), "source": site.source, "note": site.note, "matches": found})
    return out


def export(settings, to=None):
    """Write the app's data for a settings set's results. Returns the folder."""
    folder, to = files.results(settings, "results"), to or files.APP
    if not (folder / "site_matches.parquet").exists():
        raise FileNotFoundError(f"no results for settings {settings} yet: python -m analog.engine --settings {settings}")
    made = files.record(folder)
    steps = made["steps"]
    comparisons = [{"id": id, "name": step["comparison"]["name"], "bodies": step["comparison"]["bodies"], "features": [describe(f["feature"]) for f in step["comparison"]["features"]]} for id, step in steps["compare"].items()]
    measurements = [describe(feature, name) for feature, name in MEASUREMENTS.items()]
    shown = measurements + [feature for comparison in comparisons for feature in comparison["features"]]
    index = {"format": FORMAT, "settings": made["settings"], "made": made["made"], "exported": datetime.now().isoformat(timespec="seconds"), "note": made.get("note", ""), "bodies": [], "measurements": measurements, "comparisons": comparisons,
             "filters": {body: [{**rule, "name": describe(rule["feature"])["name"]} for rule in step.get("filters", [])] for body, step in steps["filters"].items()},
             "experiments": [{"id": id, "name": step["experiment"]["name"], "about": step["experiment"]["about"], "search": step["experiment"]["search"], "targets": list(dict.fromkeys(line["target"] for line in step["experiment"]["prefer"])), "no_data": step.get("no_data", {}), "combine": step["experiment"].get("combine", "rms"), "require": [{"factor": line["factor"]["id"], "target": line["target"], "min": line["min"], "max": line["max"]} for line in step["experiment"]["require"]], "lines": step.get("levels", {})} for id, step in steps["experiments"].items()],
             "sites": site_list(settings, folder, made, comparisons)}
    to.mkdir(parents=True, exist_ok=True)
    for body_id, info in made["bodies"].items():
        body = BODIES[body_id]
        columns = body_columns(body, pd.read_parquet(folder / f"{body_id}.parquet"), made, shown)
        packed = gzip.compress(json.dumps({"columns": columns}, separators=(",", ":")).encode(), compresslevel=6, mtime=0)
        files.safely(to / f"{body_id}.json.gz", lambda part: part.write_bytes(packed))
        index["bodies"].append({"id": body_id, "name": body.name, "nrows": body.grid.nrows, "ncols": body.grid.ncols, "cell_deg": body.grid.cell_deg, "cell_km": round(float(body.cell_km), 2), "others": [other for other in BODIES if other != body_id], "sources": info.get("layers", {}).get("sources", {})})
        print(f"  {body.name:<6} {len(columns):>3} columns, {(to / f'{body_id}.json.gz').stat().st_size / 1e6:4.1f} MB")
    files.safely(to / "analog.json", lambda part: part.write_text(json.dumps(index, indent=1)))
    print(f"app data for settings {made['settings']} in {to}")
    return to
