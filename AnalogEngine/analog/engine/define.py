"""Defining experiments: what there is to build them from, whether the results still follow the definitions, and checking and saving a definition. Everything listed is read from the layers, the tables on disk and the settings set, so new data, layers and factors show up here by themselves. The app's Experiments page shows the same listing and saves through the same checks (serve.py).

Run from AnalogEngine/:
    python -m analog.engine.define                      the measurements and the bodies with data for them, the comparison results, the factors and the experiments of settings/default/
    python -m analog.engine.define --settings mine
    python -m analog.engine.define new dust_storms      start settings/default/experiments/dust_storms.toml, every key explained, to fill in
"""
import re
import json
import argparse
from . import files
from .app import describe
from .run import factors, filter_lines, sites_named
from .. import experiments
from ..bodies import BODIES, sites
from ..layers import LAYERS
from ..layers.table import column


ID = re.compile(r"[a-z][a-z0-9_]*")
KEYS = ("name", "about", "search", "combine", "margin", "rank_among", "exclude", "require", "prefer", "check_sites")                           # the order a saved experiment is written in
LINE_KEYS = ("target", "factor", "min", "max", "level", "value", "source", "target_cells", "target_site", "weight", "on", "note")    # and its require and prefer lines
FACTOR_KEYS = ("id", "feature", "read", "near", "far", "better", "note")
START = '''# {id}: what the experiment is for, and where its numbers come from.
# The keys are explained in analog/experiments.py, the factors in ../factors.toml. python -m analog.engine.define lists the factors and every measurement a new factor can use.

name = "{id}"
about = ""
search = [{bodies}]              # bodies whose cells are scored, each as an analog of the other bodies named in prefer
margin = 0.03                                   # the two best scores closer than this: label both
rank_among = []                                 # filters (ids or groups in filters.toml) of the scored body: percentile ranks are among its cells passing them (none: all its cells)
exclude = []                                    # filters (ids or groups) a cell has to pass
require = [
    # {{factor = "bare", min = 50}},                                                                              min, max or both, in the measurement's own unit
]
prefer = [
    # One line per target body and factor. The level is given in one of four ways:
    # {{target = "mars", factor = "dry", level = 0.10, weight = 1, on = true}},                                   as the factor reads it (a rank for percentile)
    # {{target = "mars", factor = "cold", value = -63, source = "where it comes from", weight = 1, on = true}},   a measurement in the feature's unit, with its source
    # {{target = "mars", factor = "cold", target_cells = "median", weight = 1, on = true}},                       measured over the target body's cells: mean, median, min, max or p<number>
    # {{target = "mars", factor = "cold", target_site = "Jezero (Perseverance)", weight = 1, on = true}},         measured at a site of the target body (data/sites.csv)
]
check_sites = []                                # names of known sites (data/sites.csv) on the searched bodies that should come out well
'''


# ----------------------------------------------------------------------------- what there is

def held(settings):
    """What the tables hold: per body, the layer columns with a value in at least one cell, and per comparison of the set and body, its columns with one. The slow part of the listing, as it reads every table."""
    filled = lambda table: [name for name in table.columns if table[name].notna().any()]
    return {"layers": {body: filled(table) for body, table in files.layer_tables().items()}, "compare": {comparison: {body: filled(table) for body, table in by_body.items()} for comparison, by_body in files.compare_results(settings).items()}}


def has_data(factor, body, held):
    """Whether a body has values for a factor (for one with {target} in its feature: as an analog of any other body)."""
    features = [experiments.feature_of(factor, other) for other in BODIES if other != body]
    return any(feature.split(".")[2] in held["compare"].get(feature.split(".")[1], {}).get(body, []) if feature.startswith("compare.") else column(feature) in held["layers"].get(body, []) for feature in features)


def written(settings):
    """Every experiment file of a set: {id: (its contents, the experiment loaded from them or None, why it does not load)}. One broken file does not hide the others."""
    library, found = factors(settings), {}
    for id, contents in files.settings_files(settings, "experiments").items():
        try:
            found[id] = (contents, experiments.load(id, contents, library), "")
        except (ValueError, KeyError, TypeError) as error:
            found[id] = (contents, None, str(error.args[0] if error.args else error))
    return found


def changed(experiment, made):
    """Whether an experiment is not the one its results (their record, made) were made with."""
    return experiment is None or json.loads(json.dumps(files.plain(experiment))) != made.get("experiment")


def status(settings):
    """Whether a set's results follow its settings: when the results were made, what the app's data shows, the experiments changed since their results were made, and those that do not load."""
    made, shown, found = files.record(files.results(settings, "results")), files.record(files.APP / "analog"), written(settings)
    return {"settings": settings, "made": made.get("made"), "shown": {"settings": shown.get("settings"), "made": shown.get("made")} if shown else None,
            "changed": [id for id, (_, experiment, error) in found.items() if not error and changed(experiment, files.record(files.results(settings, "experiments") / id))],
            "removed": [id for id in made.get("steps", {}).get("experiments", {}) if id not in found], "errors": {id: error for id, (_, _, error) in found.items() if error}}


def listing(settings, tables=None):
    """Everything experiments can be built from in a settings set, as plain values: bodies, measurements (per statistic, the bodies with data), comparison results, factors (the bodies with data, the experiments using them), experiments (contents as written, whether they load, their last results), filters and sites per body, and the ways of reading. tables is what held() gave, for a caller that keeps it."""
    tables = tables or held(settings)
    measurements = []
    for layer in LAYERS.values():
        for function in layer.functions:
            prefix = f"{layer.id}_{function.id}_"
            found = {body: [name[len(prefix):].replace("_", ".") for name in columns if name.startswith(prefix)] for body, columns in tables["layers"].items()}
            names = list(dict.fromkeys(statistic for body in BODIES for statistic in found.get(body, [])))
            used = {body: files.record(files.PROCESSED / "layers" / body).get("sources", {}).get(f"{layer.id}.{function.id}") for body in found if found[body]}
            measurements.append({"id": f"{layer.id}.{function.id}", "layer": layer.name, "name": function.name, "sources": [source.dataset for source in function.sources], "used": used, "statistics": [{"id": name, "unit": describe(f"{layer.id}.{function.id}.{name}")["unit"], "bodies": [body for body in BODIES if name in found.get(body, [])]} for name in names]})
    comparisons = [{"id": comparison, "bodies": [body for body in BODIES if body in by_body], "columns": list(dict.fromkeys(name.replace(f"{other}_", "{target}_", 1) for columns in by_body.values() for name in columns for other in BODIES if name.startswith(f"{other}_")))} for comparison, by_body in tables["compare"].items()]
    library, found = factors(settings), written(settings)
    users = lambda factor: [id for id, (contents, _, _) in found.items() if any(line.get("factor") == factor for line in [*contents.get("require", []), *contents.get("prefer", [])])]
    lines = [{**line, "bodies": [body for body in BODIES if has_data(library[line["id"]], body, tables)], "used_by": users(line["id"])} for line in files.read_settings(settings, "factors.toml").get("factors", [])]
    made = {id: files.record(files.results(settings, "experiments") / id) for id in found}
    last = lambda record: {key: record.get(key, {}) for key in ("cells", "no_data", "levels", "sites")} if record else None
    return {"settings": settings, "bodies": [{"id": body.id, "name": body.name} for body in BODIES.values()], "measurements": measurements, "comparisons": comparisons, "factors": lines,
            "experiments": [{"id": id, "contents": contents, "error": error, "changed": changed(experiment, made[id]), "last": last(made[id])} for id, (contents, experiment, error) in found.items()],
            "filters": {body: [line for line in filter_lines(settings) if line["body"] == body] for body in BODIES}, "sites": {body: list(sites.load(files.SITES, body).name) for body in BODIES},
            "reads": list(experiments.READS), "better": list(experiments.BETTER), "combines": list(experiments.COMBINES), "cell_statistics": list(experiments.CELL_STATISTICS)}


# ----------------------------------------------------------------------------- checking and saving

def ordered(entry, keys):
    """An entry with its keys in the standard order; keys that are not in the standard come last, for the check to name."""
    return {key: entry[key] for key in (*keys, *entry) if key in entry}


def check(id, contents, library):
    """Raise unless contents is an experiment the engine would run: the same loading, and the sites it names are in the sites file. Returns the experiment."""
    experiment = experiments.load(id, contents, library)
    if not str(experiment.name).strip():
        raise ValueError(f"{id}: give the experiment a name")
    sites_named(experiment.check_sites, experiment.search, f"{id}, check_sites")
    for line in experiment.prefer:
        if line.target_site:
            sites_named([line.target_site], [line.target], f"{id}, prefer {line.target} {line.factor.id}, target_site")
    return experiment


def save(id, contents, settings, new=False):
    """Check an experiment and write it to the set as experiments/<id>.toml. new refuses an id that is taken."""
    if not isinstance(contents, dict) or not ID.fullmatch(str(id)):
        raise ValueError("an experiment's id is lower-case letters, digits and _, starting with a letter")
    if new and id in files.settings_files(settings, "experiments"):
        raise ValueError(f"there already is an experiment called {id}")
    contents = ordered({**contents, **{kind: [ordered(line, LINE_KEYS) for line in contents.get(kind, [])] for kind in ("require", "prefer") if kind in contents}}, KEYS)
    check(id, contents, factors(settings))
    files.write_settings(settings, f"experiments/{id}.toml", contents)


def remove(id, settings):
    """Delete an experiment's file from the set. Results made with it stay until the results step runs again."""
    if id not in files.settings_files(settings, "experiments"):
        raise ValueError(f"no experiment called {id} in settings/{settings}/experiments/")
    (files.settings_folder(settings) / "experiments" / f"{id}.toml").unlink()


def save_factors(lines, settings):
    """Check the factors and write them to the set's factors.toml. Refused while an experiment of the set would no longer load with them, such as one using a factor that is gone."""
    lines = [ordered(line, FACTOR_KEYS) for line in lines]
    library = experiments.load_factors(lines)
    for id, contents in files.settings_files(settings, "experiments").items():
        experiments.load(id, contents, library)
    files.write_settings(settings, "factors.toml", {"factors": lines})


def start(id, settings):
    """Write a new experiment file to fill in. Returns its path."""
    path = files.settings_folder(settings) / "experiments" / f"{id}.toml"
    if path.exists():
        raise FileExistsError(f"{path} already exists")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(START.format(id=id, bodies=", ".join(f'"{body}"' for body in BODIES)), encoding="utf-8")
    return path


# ----------------------------------------------------------------------------- command line

def statistics(names):
    """Statistics as one short text: mean min max, or {mean max min range}.{mean min max p90} for statistics over time."""
    first, second = list(dict.fromkeys(name.split(".")[0] for name in names)), list(dict.fromkeys(name.split(".")[1] for name in names if "." in name))
    return f"{{{' '.join(first)}}}.{{{' '.join(second)}}}" if second and len(first) * len(second) == len(names) else " ".join(names)


def show(settings):
    found, name = listing(settings), lambda bodies: " ".join(BODIES[body].name for body in bodies) or "no body yet"
    print("Measurements, written layer.function.statistic, and the bodies with data")
    for measurement in found["measurements"]:
        names, bodies = [statistic["id"] for statistic in measurement["statistics"]], [body for body in BODIES if any(body in statistic["bodies"] for statistic in measurement["statistics"])]
        print(f"  {measurement['id']:<28} {name(bodies):<16} {statistics(names) if names else 'no data: ' + ', '.join(measurement['sources'])}")
    print("Comparison results, written compare.<comparison>.<column>")
    for comparison in found["comparisons"]:
        print(f"  {'compare.' + comparison['id']:<28} {name(comparison['bodies']):<16} {' '.join(comparison['columns'])}")
    print(f"Factors (settings/{settings}/factors.toml)")
    for factor in found["factors"]:
        print(f"  {factor['id']:<24} {factor['feature']:<38} {factor['read']:<11} {factor['better']:<7} {name(factor['bodies']):<16} {'used by ' + ', '.join(factor['used_by']) if factor['used_by'] else 'not used'}")
    print(f"Experiments (settings/{settings}/experiments/)")
    for experiment in found["experiments"]:
        contents = experiment["contents"]
        targets = list(dict.fromkeys(line.get("target") for line in contents.get("prefer", []) if line.get("target") in BODIES))
        state = f"does not load: {experiment['error']}" if experiment["error"] else "changed since its results were made" if experiment["changed"] else "results follow it"
        print(f"  {experiment['id']:<12} {str(contents.get('name', '')):<20} searches {name([body for body in contents.get('search', []) if body in BODIES])}; analogs of {name(targets)}; {len(contents.get('require', []))} required, {len(contents.get('prefer', []))} preferred, {len(contents.get('check_sites', []))} check sites; {state}")


def main():
    parser = argparse.ArgumentParser(prog="python -m analog.engine.define", description="List what experiments can be built from, or start a new experiment file.")
    parser.add_argument("command", nargs="*", metavar="new <id>", help="start a new experiment file (default: list what there is)")
    parser.add_argument("--settings", default="default", help="settings set (default: default)")
    args = parser.parse_args()
    try:
        if not args.command:
            show(args.settings)
        elif len(args.command) == 2 and args.command[0] == "new" and ID.fullmatch(args.command[1]):
            print(f"wrote {start(args.command[1], args.settings)}: fill it in, then python -m analog.engine experiments" + (f" --settings {args.settings}" if args.settings != "default" else ""))
        else:
            parser.error("write: new <id>, with an id of lower-case letters, digits and _")
    except (FileNotFoundError, FileExistsError, ValueError, KeyError) as error:
        parser.error(str(error))


if __name__ == "__main__":
    main()
