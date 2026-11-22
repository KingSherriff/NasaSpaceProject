"""Sharing a run: one file holding a settings set, the sites it used and the engine's output (the results step), so someone else can load it and see what was made and how, without the raw data.

The file is a zip ending in .analog.zip:
    manifest.json               the results record (settings, sources, steps, when) with the format and the sender's note
    settings/                   the settings set's files
    sites.csv                   the sites used
    results/<body>.parquet      every cell of each body with its measurements and every step's results
    results/site_matches.parquet

Loading puts the settings in settings/<name>/ and the rest in data/processed/<name>/, like a set made here: it can be looked at, changed and run again (running again needs the downloads).

Run from AnalogEngine/:
    python -m analog.engine.share export                                     the default set, to exports/default-<date>.analog.zip
    python -m analog.engine.share export --settings mine --note "forest at 20%"
    python -m analog.engine.share load exports/mine-2026-11-19.analog.zip    or --as othername
    python -m analog.engine.share show mine                                  what a set's results hold
"""
import json
import zipfile
import argparse
import pandas as pd
import pyarrow.parquet as pq
from pathlib import Path
from datetime import date
from . import files
from ..bodies import BODIES


FORMAT = "analog results 2"


def export(settings, note="", to=None):
    """Pack a settings set, the sites and the set's results into one file. Returns its path."""
    folder = files.results(settings, "results")
    if not folder.is_dir():
        raise FileNotFoundError(f"no results for settings {settings} yet: python -m analog.engine --settings {settings}")
    path = Path(to) if to else files.EXPORTS / f"{settings}-{date.today()}.analog.zip"
    path.parent.mkdir(parents=True, exist_ok=True)
    settings_folder = files.settings_folder(settings)
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as archive:
        archive.writestr("manifest.json", json.dumps({"format": FORMAT, "note": note, **files.record(folder)}, indent=2))
        for file in sorted(settings_folder.rglob("*")):
            if file.is_file():
                archive.write(file, f"settings/{file.relative_to(settings_folder).as_posix()}")
        archive.write(files.SITES, "sites.csv")
        for table in sorted(folder.glob("*.parquet")):
            archive.write(table, f"results/{table.name}")
    return path


def target(member, places):
    """Where a file of the zip goes, refusing anything that would land outside its folder."""
    top, _, rest = member.partition("/")
    folder = places.get(top if rest else member)
    if folder is None or rest and not (folder / rest).resolve().is_relative_to(folder.resolve()):
        raise ValueError(f"unexpected file in the shared file: {member}")
    return (folder / rest).resolve() if rest else folder


def load(path, name=None):
    """Unpack a shared file as a settings set and its results. Returns the name it was loaded as."""
    with zipfile.ZipFile(path) as archive:
        manifest = json.loads(archive.read("manifest.json"))
        if manifest.get("format") != FORMAT:
            raise ValueError(f"{path} is not a shared Analog file ({FORMAT})")
        name = name or manifest["settings"]
        settings_folder, results = files.SETTINGS / name, files.results(name, "results")
        if settings_folder.exists() or results.exists():
            raise FileExistsError(f"settings or results called {name} already exist here; load it under another name with --as")
        places = {"settings": settings_folder, "results": results, "sites.csv": results.parent / "sites.csv", "manifest.json": results.with_suffix(".json")}
        for member in archive.namelist():
            if member.endswith("/"):
                continue
            destination = target(member, places)
            destination.parent.mkdir(parents=True, exist_ok=True)
            content = archive.read(member)
            if member == "manifest.json":
                content = json.dumps({**manifest, "loaded_as": name, "loaded_from": Path(path).name}, indent=2).encode()
            destination.write_bytes(content)
    return name


def summary(name):
    """Print what a set's results hold: when and how they were made, the bodies, the labels per experiment and each site's best match."""
    folder = files.results(name, "results")
    made = files.record(folder)
    print(f"Results of settings {made.get('settings', name)}, made {made.get('made', '?')}" + (f", loaded as {name}" if made.get("loaded_as") else ""))
    if made.get("note"):
        print(f"  note: {made['note']}")
    for body, info in made.get("bodies", {}).items():
        sources = ", ".join(sorted(set(info.get("layers", {}).get("sources", {}).values())))
        print(f"  {info['name']:<6} {info['cells']:>8,} cells of {info['cell_km']} km, from {sources or 'no data'}")
    name_of = lambda body: BODIES[body].name if body in BODIES else body
    columns = {body: pq.read_schema(folder / f"{body}.parquet").names for body in made.get("bodies", {})}
    for experiment in made.get("steps", {}).get("experiments", {}):
        for body, names in columns.items():
            if (label := f"experiment_{experiment}_label") not in names:
                continue
            labels = pd.read_parquet(folder / f"{body}.parquet", columns=[label]).iloc[:, 0]
            counts = ", ".join(f"{text} {count:,}" for text, count in labels[labels != ""].value_counts().items())
            print(f"  {experiment:<10} {name_of(body):<6} {(labels != '').sum():>8,} site cells ({counts or 'none'})")
    matches = folder / "site_matches.parquet"
    if matches.exists() and len(table := pd.read_parquet(matches)):
        for row in table[table["rank"] == 1].itertuples():
            print(f"    {name_of(row.site_body):<5} {row.site:<36} best {name_of(row.match_body)} match {row.match_lat:7.2f}, {row.match_lon:8.2f}  similarity {row.similarity:.3f} ({row.comparison})")


def main():
    parser = argparse.ArgumentParser(prog="python -m analog.engine.share", description="Share a settings set with its results as one file, or load such a file.")
    commands = parser.add_subparsers(dest="command", required=True)
    exporting = commands.add_parser("export", help="pack a settings set and its results into one file")
    exporting.add_argument("--settings", default="default", help="settings set (default: default)")
    exporting.add_argument("--note", default="", help="a note for whoever opens the file, such as what to look at")
    exporting.add_argument("--to", help="where to write the file (default: exports/<set>-<date>.analog.zip)")
    loading = commands.add_parser("load", help="unpack a shared file as a settings set with its results")
    loading.add_argument("file")
    loading.add_argument("--as", dest="name", help="name to load it under (default: the sender's settings name)")
    showing = commands.add_parser("show", help="what a set's results hold")
    showing.add_argument("name", nargs="?", default="default")
    args = parser.parse_args()

    try:
        if args.command == "export":
            path = export(args.settings, args.note, args.to)
            print(f"wrote {path} ({path.stat().st_size / 1e6:.1f} MB)")
        elif args.command == "load":
            name = load(args.file, args.name)
            print(f"loaded as settings/{name}/ with its results in data/processed/{name}/")
            summary(name)
        else:
            summary(args.name)
    except (FileNotFoundError, FileExistsError, ValueError) as error:
        parser.error(str(error))


if __name__ == "__main__":
    main()
