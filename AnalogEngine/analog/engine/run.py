"""Runs the engine: its steps in order for a settings set, or only the steps named. Each step loads its inputs and settings, calls the part of the engine that does the work, saves its results (files.py) and reports.

    layers        each body's table from the downloads (analog.layers). Made from the data alone, so shared by every settings set
    filters       which cells pass each filter (analog.filters)
    compare       how alike the cells of different bodies are, every body with every other, both ways (analog.compare)
    experiments   how well cells of each searched body suit each experiment as an analog of another body (analog.experiments, written with the set's factors); uses the compare results of the same set
    results       the engine's output: per body, one table of every cell with its measurements and every step's results, plus the site matches, with a record of everything that made them (data/processed/<set>/results/). analog.engine.share packs it into one file to send
    app           a slim copy of the results for the app (AnalogApp/public/data/, analog.engine.app); then npm run dev in AnalogApp/ shows them

Filters are applied afresh wherever a step needs them, so they always follow the settings.

Run from AnalogEngine/:
    python -m analog.engine                                         every step, with settings/default/
    python -m analog.engine experiments --settings mine             one step, with settings/mine/
    python -m analog.engine layers --bodies moon mars               layers of those bodies only
    python -m analog.engine layers --source temperature.air=worldclim --redo terrain.slope points
"""
import argparse
import pandas as pd
from datetime import datetime
from . import files, share, app
from .. import filters, compare, experiments
from ..bodies import BODIES, sites
from ..layers import LAYERS
from ..layers.table import values


STEPS = ["layers", "filters", "compare", "experiments", "results", "app"]
COLUMNS = {"<layer>_<function>_<statistic>": "measurements (analog.layers)", "filters_*": "filter results: pass_<id>, passes_all, excluded_by (analog.filters)", "compare_<comparison>_*": "comparison results (analog.compare)", "experiment_<experiment>_*": "score_<body>, label, quality (analog.experiments)"}


# ----------------------------------------------------------------------------- settings of a set

def filter_lines(settings):
    return files.read_settings(settings, "filters.toml").get("filters", [])


def comparisons(settings):
    return {id: compare.load(id, contents) for id, contents in files.settings_files(settings, "compare").items()}


def factors(settings):
    return experiments.load_factors(files.read_settings(settings, "factors.toml").get("factors", []))


def defined(settings):
    """The experiments of a settings set, each written out with the set's factors."""
    library = factors(settings)
    return {id: experiments.load(id, contents, library) for id, contents in files.settings_files(settings, "experiments").items()}


def sites_named(names, bodies, where):
    """Per body, its sites (data/sites.csv) called one of names. A name none of the bodies has stops the run."""
    found = {body: (table := sites.load(files.SITES, body))[table.name.isin(names)].reset_index(drop=True) for body in bodies}
    if unknown := [name for name in names if not any(name in set(table.name) for table in found.values())]:
        raise ValueError(f"{where}: no site called {', '.join(unknown)} on {', '.join(BODIES[body].name for body in bodies)} in {files.SITES.name}")
    return found


# ----------------------------------------------------------------------------- steps

def run_layers(body_id, picks={}, redo=()):
    """A body's layer table: every function that has a source, from its saved copy unless named in redo. picks maps "layer.function" to a dataset id. A function whose downloads are gone keeps the result saved from them: it can be used but not computed again."""
    body, folder = BODIES[body_id], files.PROCESSED / "layers"
    cells, used, passes = body.grid.cells().set_index("cell_id"), {}, {}
    print(f"{body.name}: {body.grid.size:,} cells of {body.grid.cell_deg:.4g} degrees ({body.cell_km:.1f} km)")
    for layer in LAYERS.values():
        for function in layer.functions:
            key = f"{layer.id}.{function.id}"
            if not function.sources_for(body):
                continue
            kept = folder / body.id / f"grid-{body.grid.nrows}" / layer.id / function.id
            source = function.source_for(body, picks.get(key, "")) or next((source for source in function.sources_for(body) if (kept / f"{source.dataset}.parquet").exists()), None)
            if source is None:
                print(f"  {key:<30} {function.missing(body)}")
                continue
            saved, note = kept / f"{source.dataset}.parquet", "" if source.downloaded else "  (saved copy; the download is not on disk)"
            if saved.exists() and (note or (key not in redo and layer.id not in redo)):
                table = pd.read_parquet(saved)
            else:
                print(f"  {key:<30} {source.dataset}, computing", end="\r")
                table = function.compute(source, body, passes)
                files.safely(saved, table.to_parquet)
            cells = cells.join(table.add_prefix(f"{layer.id}_{function.id}_"))
            used[key] = source.dataset
            print(f"  {key:<30} {source.dataset:<16} {table.notna().any(axis=1).sum():>9,} cells with a value{note}")
    files.write(folder / body.id, cells, {"grid_rows": body.grid.nrows, "sources": used})
    print(f"  saved {len(cells):,} cells and {len(cells.columns)} columns")


def run_filters(body_id, settings):
    """Apply a body's filters, report how many cells each lets through, and check the body's check_sites of filters.toml, which should all pass."""
    body, rules, table = BODIES[body_id], filters.load(filter_lines(settings), body_id), files.layer_table(body_id)
    results, no_data = filters.apply(table, rules)
    print(f"{body.name}: {len(table):,} cells, {sum(rule.on for rule in rules)} of {len(rules)} filters on")
    for rule in rules:
        if not rule.on:
            print(f"  {rule.id:<12} off")
        elif rule.id in no_data:
            print(f"  {rule.id:<12} {rule.feature:<28} {rule.bounds():<10} no data, so every cell gets {rule.if_missing}")
        else:
            print(f"  {rule.id:<12} {rule.feature:<28} {rule.bounds():<10} {results[f'pass_{rule.id}'].sum():>9,} cells pass")
    print(f"  {'all':<12} {'':<28} {'':<10} {results.passes_all.sum():>9,} cells pass")
    files.write(files.results(settings, "filters") / body_id, results, {"settings": settings, "filters": rules})
    checked = sites_named(files.read_settings(settings, "filters.toml").get("check_sites", {}).get(body_id, []), [body_id], "filters.toml, check_sites")[body_id]
    if len(checked):
        print("  check sites:")
    for site in checked.itertuples():
        failed = [rule for rule in rules if rule.on and not results.at[site.cell_id, f"pass_{rule.id}"]]
        reasons = [f"{rule.id} ({values(table, rule.feature).at[site.cell_id]:.3g}, wants {rule.bounds()})" for rule in failed]
        print(f"    {site.name:<34} {'passes' if not failed else 'excluded by ' + ', '.join(reasons)}")


def run_compare(comparison, settings):
    """Run one comparison and report, for each body, how alike its cells are to each other body's, and the best match of each of its sites (data/sites.csv) on each other body."""
    tables = {body: files.layer_table(body) for body in comparison.bodies}
    taking_part = {}
    for body, groups in comparison.filters.items():
        rules = filters.load(filter_lines(settings), body)
        taking_part[body] = filters.passed(filters.apply(tables[body], rules)[0], rules, groups=groups)
    references = {body: sites.load(files.SITES, body) for body in comparison.bodies}
    results, center, spread = compare.run(comparison, tables, taking_part, references)
    scale = {feature.feature: {"center": round(float(c), 6), "spread": round(float(s), 6)} for feature, c, s in zip(comparison.features, center, spread)}
    files.write(files.results(settings, "compare") / comparison.id, results, {"settings": settings, "comparison": comparison, "scale": scale})

    print(f"{comparison.name}: {len(comparison.features)} features; {', '.join(BODIES[body].name for body in comparison.bodies)}, each compared with the others")
    took_part = {}
    for body in comparison.bodies:
        others = [other for other in comparison.bodies if other != body]
        took_part[body] = results[body][f"{others[0]}_like"].notna()
        rule = f" and pass {', '.join(comparison.filters[body])}" if body in comparison.filters else ""
        likeness = " | ".join(f"{BODIES[other].name} median {results[body][f'{other}_like'].median():.3f}, best {results[body][f'{other}_like'].max():.3f}" for other in others)
        print(f"  {BODIES[body].name:<5} {took_part[body].sum():>7,} cells taking part (have every feature{rule}); likeness to {likeness}")
    for (body, site), matches in results["sites"].groupby(["site_body", "site"], sort=False):
        best = " | ".join(f"{BODIES[row.match_body].name} {row.match_lat:7.2f}, {row.match_lon:8.2f} similarity {row.similarity:.3f}" for row in matches[matches["rank"] == 1].itertuples())
        print(f"    {BODIES[body].name:<5} {site:<36} best match: {best}")
    if skipped := [f"{name} ({body})" for body, table in references.items() for name, cell in zip(table.name, table.cell_id) if not took_part[body].get(cell, False)]:
        print(f"  not taking part (a feature has no value there, or the cell does not pass the filters): {', '.join(skipped)}")


def run_experiments(chosen, settings):
    """Run experiments on the cells of the bodies each one searches, and check each one's check_sites: each should be a site and stand above most other sites (above half of them is what any cell would do by chance)."""
    compared, tables, places = files.compare_results(settings), files.layer_tables(), {body: sites.load(files.SITES, body) for body in BODIES}
    rules = {body: filters.load(filter_lines(settings), body) for body in tables}
    for experiment in chosen:
        results, no_data, levels, checked, cells = {}, {}, {}, {}, {}
        known = sites_named(experiment.check_sites, experiment.search, f"{experiment.id}.toml, check_sites")
        print(experiment.name)
        for body in experiment.search:
            if not experiments.targets(experiment, body):
                print(f"  {BODIES[body].name:<5} not scored: no preferences for another body")
                continue
            if body not in tables:
                files.layer_table(body)
            results[body], no_data[body], levels[body] = experiments.run(experiment, body, tables, filters.apply(tables[body], rules[body])[0], rules[body], compared, places)
            labels = results[body].label
            cells[body] = {label: int(count) for label, count in labels[labels != ""].value_counts().items()}
            counts = ", ".join(f"{label} {count:,}" for label, count in cells[body].items())
            print(f"  {BODIES[body].name:<5} {(labels != '').sum():>7,} site cells ({counts or 'none'})" + (f"; no data for {', '.join(no_data[body])}" if no_data[body] else ""))
            for found in levels[body]:
                if found["measured"] is not None and found["measured"] == found["measured"]:
                    print(f"    {found['factor']} as {BODIES[found['target']].name}: {found['measured']:.4g} measured, read as level {found['level']:.3f}")
            ranked, checked[body] = results[body].quality[labels != ""], []
            for site in known[body].itertuples():
                label, quality = labels.at[site.cell_id], float(results[body].at[site.cell_id, "quality"])
                above = float((ranked < quality).mean()) if label else None
                checked[body].append({"site": site.name, "label": label, "quality": quality if label else None, "above": above})
                print(f"    {site.name:<34} {label + f'  quality {quality:.2f}, above {above:.0%} of site cells' if label else 'no label'}")
            if found := [check["above"] for check in checked[body] if check["label"]]:
                print(f"    check sites: {len(found)} of {len(checked[body])} with a label, at the median above {pd.Series(found).median():.0%} of site cells (50% is chance)")
        files.write(files.results(settings, "experiments") / experiment.id, results, {"settings": settings, "experiment": experiment, "cells": cells, "no_data": no_data, "levels": levels, "sites": checked})


def run_results(settings):
    """The engine's output for a settings set: per body, every cell's measurements and every step's results in one table, and every comparison's site matches, saved with a record of the settings, sources and steps that made them."""
    compared, scored = list(comparisons(settings)), list(defined(settings))
    tables, bodies, steps = {}, {}, {"filters": {}, "compare": {}, "experiments": {}}
    for body in BODIES.values():
        if not (files.PROCESSED / "layers" / f"{body.id}.parquet").exists():
            continue
        parts = [files.layer_table(body.id)]
        filtered = files.results(settings, "filters") / body.id
        if filtered.with_suffix(".parquet").exists():
            parts.append(pd.read_parquet(filtered.with_suffix(".parquet")).add_prefix("filters_"))
            steps["filters"][body.id] = files.record(filtered)
        for comparison in compared:
            folder = files.results(settings, "compare") / comparison
            if (folder / f"{body.id}.parquet").exists():
                parts.append(pd.read_parquet(folder / f"{body.id}.parquet").add_prefix(f"compare_{comparison}_"))
                steps["compare"][comparison] = files.record(folder)
        for experiment in scored:
            folder = files.results(settings, "experiments") / experiment
            if (folder / f"{body.id}.parquet").exists():
                parts.append(pd.read_parquet(folder / f"{body.id}.parquet").add_prefix(f"experiment_{experiment}_"))
                steps["experiments"][experiment] = files.record(folder)
        tables[body.id] = pd.concat(parts, axis=1)
        bodies[body.id] = {"name": body.name, "cells": len(tables[body.id]), "grid_rows": body.grid.nrows, "cell_km": round(float(body.cell_km), 2), "layers": files.record(files.PROCESSED / "layers" / body.id)}
    missing = [f"compare {name}" for name in compared if name not in steps["compare"]] + [f"experiment {name}" for name in scored if name not in steps["experiments"]]
    matches = [pd.read_parquet(path).assign(comparison=path.parent.name) for path in (files.results(settings, "compare") / name / "sites.parquet" for name in compared) if path.exists()]
    tables["site_matches"] = pd.concat(matches, ignore_index=True) if matches else pd.DataFrame()
    made = {"settings": settings, "made": datetime.now().isoformat(timespec="seconds"), "bodies": bodies, "steps": steps, "columns": COLUMNS}
    files.write(files.results(settings, "results"), tables, made)
    if missing:
        print(f"  not in the results because they have not been run with these settings: {', '.join(missing)}")
    share.summary(settings)


def run(steps=STEPS, settings="default", bodies=(), picks={}, redo=()):
    """Run steps in the engine's order. bodies limits layers and filters to those bodies."""
    files.settings_folder(settings)
    heading = lambda step: print(f"[{step}]", flush=True)        # also how the server (serve.py) knows which step is running
    if "layers" in steps:
        heading("layers")
        for body in bodies or BODIES:
            run_layers(body, picks, redo)
    if "filters" in steps:
        heading("filters")
        for body in bodies or list(dict.fromkeys(line["body"] for line in filter_lines(settings))):
            run_filters(body, settings)
    if "compare" in steps:
        heading("compare")
        for comparison in comparisons(settings).values():
            run_compare(comparison, settings)
    if "experiments" in steps:
        heading("experiments")
        run_experiments(list(defined(settings).values()), settings)
    if "results" in steps:
        heading("results")
        run_results(settings)
    if "app" in steps:
        heading("app")
        app.export(settings)


def main():
    functions = {f"{layer.id}.{function.id}": function for layer in LAYERS.values() for function in layer.functions}
    parser = argparse.ArgumentParser(prog="python -m analog.engine", description="Run the engine's steps in order: " + ", ".join(STEPS) + ".")
    parser.add_argument("steps", nargs="*", metavar="step", help="steps to run (default: all of them)")
    parser.add_argument("--settings", default="default", help="settings set in settings/ (default: default)")
    parser.add_argument("--bodies", nargs="+", default=[], metavar="body", help="bodies for the layers and filters steps (default: all of them)")
    parser.add_argument("--source", nargs="+", default=[], metavar="layer.function=dataset", help="layers: use this source for a function instead of the default")
    parser.add_argument("--redo", nargs="+", default=[], metavar="layer.function", help="layers: compute these functions, or whole layers, again instead of reusing their saved copy")
    args = parser.parse_args()

    if unknown := [step for step in args.steps if step not in STEPS]:
        parser.error(f"unknown step {', '.join(unknown)}; choose from {', '.join(STEPS)}")
    try:
        files.settings_folder(args.settings)
    except FileNotFoundError as error:
        parser.error(str(error))
    if unknown := [body for body in args.bodies if body not in BODIES]:
        parser.error(f"unknown body {', '.join(unknown)}; choose from {', '.join(BODIES)}")
    if wrong := [pick for pick in args.source if "=" not in pick]:
        parser.error(f"write a source as layer.function=dataset, not {', '.join(wrong)}")
    picks = dict(pick.split("=", 1) for pick in args.source)
    for key, dataset in picks.items():
        if key not in functions:
            parser.error(f"unknown function {key}; choose from {', '.join(functions)}")
        if dataset not in [source.dataset for source in functions[key].sources]:
            parser.error(f"{dataset} is not a source of {key}; its sources are {', '.join(source.dataset for source in functions[key].sources)}")
    if unknown := [name for name in args.redo if name not in functions and name not in LAYERS]:
        parser.error(f"unknown layer or function {', '.join(unknown)}")
    run([step for step in STEPS if step in args.steps] or STEPS, args.settings, args.bodies, picks, args.redo)
