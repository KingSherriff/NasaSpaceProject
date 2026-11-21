"""Runs the engine: its steps in order for a settings set, or only the steps named. Each step loads its inputs and settings, calls the part of the engine that does the work, saves its results (files.py) and reports.

    layers    each body's table from the downloads (analog.layers). Made from the data alone, so shared by every settings set
    filters   which cells pass each filter (analog.filters)
    compare   how alike cells on Earth and other bodies are (analog.compare)
    scoring   how well each Earth cell suits each application (analog.scoring); uses the compare results of the same set
    results   the engine's output: per body, one table of every cell with its measurements and every step's results, plus the site matches, with a record of everything that made them (data/processed/<set>/results/). analog.engine.share packs it into one file to send

Filters are applied afresh wherever a step needs them, so they always follow the settings.

Run from AnalogEngine/:
    python -m analog.engine                                         every step, with settings/default/
    python -m analog.engine scoring --settings mine                 one step, with settings/mine/
    python -m analog.engine layers --bodies moon mars               layers of those bodies only
    python -m analog.engine layers --source temperature.air=worldclim --redo terrain.slope points
"""
import argparse
import pandas as pd
from datetime import datetime
from . import files, share
from .. import filters, compare, scoring
from ..bodies import BODIES, sites
from ..layers import LAYERS
from ..layers.table import values


STEPS = ["layers", "filters", "compare", "scoring", "results"]
COLUMNS = {"<layer>_<function>_<statistic>": "measurements (analog.layers)", "filters_*": "filter results: pass_<id>, passes_all, excluded_by (analog.filters)", "compare_<comparison>_*": "comparison results (analog.compare)", "scoring_<application>_*": "score_<body>, label, quality (analog.scoring)"}


# ----------------------------------------------------------------------------- settings of a set

def filter_lines(settings):
    return files.read_settings(settings, "filters.toml").get("filters", [])


def comparisons(settings):
    return {id: compare.load(id, contents) for id, contents in files.settings_files(settings, "compare").items()}


def applications(settings):
    return {id: scoring.load(id, contents) for id, contents in files.settings_files(settings, "scoring").items()}


# ----------------------------------------------------------------------------- steps

def run_layers(body_id, picks={}, redo=()):
    """A body's layer table: every function that has a source, from its saved copy unless named in redo. picks maps "layer.function" to a dataset id."""
    body, folder = BODIES[body_id], files.PROCESSED / "layers"
    cells, used, passes = body.grid.cells().set_index("cell_id"), {}, {}
    print(f"{body.name}: {body.grid.size:,} cells of {body.grid.cell_deg:.4g} degrees ({body.cell_km:.1f} km)")
    for layer in LAYERS.values():
        for function in layer.functions:
            key = f"{layer.id}.{function.id}"
            if not function.sources_for(body):
                continue
            source = function.source_for(body, picks.get(key, ""))
            if source is None:
                print(f"  {key:<30} {function.missing(body)}")
                continue
            saved = folder / body.id / f"grid-{body.grid.nrows}" / layer.id / function.id / f"{source.dataset}.parquet"
            if saved.exists() and key not in redo and layer.id not in redo:
                table = pd.read_parquet(saved)
            else:
                print(f"  {key:<30} {source.dataset}, computing", end="\r")
                table = function.compute(source, body, passes)
                saved.parent.mkdir(parents=True, exist_ok=True)
                table.to_parquet(saved)
            cells = cells.join(table.add_prefix(f"{layer.id}_{function.id}_"))
            used[key] = source.dataset
            print(f"  {key:<30} {source.dataset:<16} {table.notna().any(axis=1).sum():>9,} cells with a value")
    files.write(folder / body.id, cells, {"grid_rows": body.grid.nrows, "sources": used})
    print(f"  saved {len(cells):,} cells and {len(cells.columns)} columns")


def run_filters(body_id, settings):
    """Apply a body's filters, report how many cells each lets through, and check the screening sites, which should all pass."""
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
    print("  screening sites:")
    for site in sites.used_for(files.SITES, body_id, "screening").itertuples():
        failed = [rule for rule in rules if rule.on and not results.at[site.cell_id, f"pass_{rule.id}"]]
        reasons = [f"{rule.id} ({values(table, rule.feature).at[site.cell_id]:.3g}, wants {rule.bounds()})" for rule in failed]
        print(f"    {site.name:<34} {'passes' if not failed else 'excluded by ' + ', '.join(reasons)}")


def run_compare(comparison, settings):
    """Run one comparison and report likeness and each reference site's best Earth match."""
    tables = {body: files.layer_table(body) for body in ["earth", *comparison.bodies]}
    rules = filters.load(filter_lines(settings), "earth")
    earth_cells = filters.passed(filters.apply(tables["earth"], rules)[0], rules, groups=comparison.earth_filters)
    references = {body: sites.used_for(files.SITES, body, "reference") for body in comparison.bodies}
    results, center, spread = compare.run(comparison, tables, earth_cells, references)
    scale = {feature.feature: {"center": round(float(c), 6), "spread": round(float(s), 6)} for feature, c, s in zip(comparison.features, center, spread)}
    files.write(files.results(settings, "compare") / comparison.id, results, {"settings": settings, "comparison": comparison, "scale": scale})

    taking_part = results["earth"][f"{comparison.bodies[0]}_like"].notna().sum()
    print(f"{comparison.name}: {len(comparison.features)} features, {taking_part:,} Earth cells taking part (pass {', '.join(comparison.earth_filters)} and have every feature)")
    for body in comparison.bodies:
        like = results["earth"][f"{body}_like"].dropna()
        print(f"  {BODIES[body].name:<5} Earth cells' likeness: median {like.median():.3f}, best {like.max():.3f} | {results[body].earth_like.notna().sum():,} {BODIES[body].name} cells matched")
    for (body, site), matches in results["sites"].groupby(["body", "site"], sort=False):
        best = matches.iloc[0]
        print(f"    {BODIES[body].name:<5} {site:<36} best Earth match {best.earth_lat:7.2f}, {best.earth_lon:8.2f}  similarity {best.similarity:.3f}")
    matched = {body: set(results[body].index[results[body].earth_like.notna()]) for body in comparison.bodies}
    if skipped := [f"{name} ({body})" for body, table in references.items() for name, cell in zip(table.name, table.cell_id) if cell not in matched[body]]:
        print(f"  no data at: {', '.join(skipped)}")


def run_scoring(chosen, settings):
    """Score applications on Earth's cells and check each application's known sites, which should get a label."""
    table, rules, compared = files.layer_table("earth"), filters.load(filter_lines(settings), "earth"), files.compare_results(settings)
    filter_results = filters.apply(table, rules)[0]
    for application in chosen:
        results, missing = scoring.run(application, table, filter_results, rules, compared)
        files.write(files.results(settings, "scoring") / application.id, results, {"settings": settings, "application": application})
        counts = ", ".join(f"{label} {count:,}" for label, count in results.label[results.label != ""].value_counts().items())
        print(f"{application.name}: {(results.label != '').sum():,} site cells ({counts or 'none'})")
        if missing:
            print(f"  no data for {', '.join(missing)}")
        for site in sites.used_for(files.SITES, "earth", application.id).itertuples():
            label, quality = results.at[site.cell_id, "label"], results.at[site.cell_id, "quality"]
            print(f"    {site.name:<34} {label + f'  quality {quality:.2f}' if label else 'no label'}")


def run_results(settings):
    """The engine's output for a settings set: per body, every cell's measurements and every step's results in one table, and every comparison's site matches, saved with a record of the settings, sources and steps that made them."""
    compared, scored = list(comparisons(settings)), list(applications(settings))
    tables, bodies, steps = {}, {}, {"filters": {}, "compare": {}, "scoring": {}}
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
        for application in scored if body.id == "earth" else []:
            path = files.results(settings, "scoring") / application
            if path.with_suffix(".parquet").exists():
                parts.append(pd.read_parquet(path.with_suffix(".parquet")).add_prefix(f"scoring_{application}_"))
                steps["scoring"][application] = files.record(path)
        tables[body.id] = pd.concat(parts, axis=1)
        bodies[body.id] = {"name": body.name, "cells": len(tables[body.id]), "grid_rows": body.grid.nrows, "cell_km": round(float(body.cell_km), 2), "layers": files.record(files.PROCESSED / "layers" / body.id)}
    missing = [f"compare {name}" for name in compared if name not in steps["compare"]] + [f"scoring {name}" for name in scored if name not in steps["scoring"]]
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
    if "layers" in steps:
        for body in bodies or BODIES:
            run_layers(body, picks, redo)
    if "filters" in steps:
        for body in bodies or list(dict.fromkeys(line["body"] for line in filter_lines(settings))):
            run_filters(body, settings)
    if "compare" in steps:
        for comparison in comparisons(settings).values():
            run_compare(comparison, settings)
    if "scoring" in steps:
        run_scoring(list(applications(settings).values()), settings)
    if "results" in steps:
        run_results(settings)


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
