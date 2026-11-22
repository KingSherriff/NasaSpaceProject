"""The engine's files: where they are, reading settings, and saving and loading results. Everything lives under AnalogEngine/:

    settings/<set>/     the choices a run uses: filters.toml, compare/*.toml, scoring/*.toml. default is the standard set; copy it to try a variant and run with --settings <name>
    data/sites.csv      curated places on every body (analog.bodies.sites)
    data/processed/     results: layers/<body> (made from the data alone), <set>/<step>/<name> (made with a settings set) and <set>/results/ (everything per body, the engine's output), each with a .json of the same name saying how it was made
    exports/            shareable files of a settings set with its results (analog.engine.share)

Downloads go to data/raw/, which belongs to analog.download. The app's data goes to AnalogApp/public/data/, next to AnalogEngine/ (analog.engine.app).
"""
import json
import tomllib
import dataclasses
import numpy as np
import pandas as pd
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
SETTINGS = ROOT / "settings"
PROCESSED = ROOT / "data" / "processed"
SITES = ROOT / "data" / "sites.csv"
EXPORTS = ROOT / "exports"
APP = ROOT.parent / "AnalogApp" / "public" / "data"


# ----------------------------------------------------------------------------- settings

def settings_folder(name):
    """The folder of a settings set."""
    folder = SETTINGS / name
    if not folder.is_dir():
        raise FileNotFoundError(f"no settings set called {name}; the sets are {', '.join(sorted(path.name for path in SETTINGS.iterdir() if path.is_dir()))}")
    return folder


def read_settings(name, file):
    """One settings file of a set, such as filters.toml, as a dict; empty if the set has no such file."""
    path = settings_folder(name) / file
    return tomllib.loads(path.read_text(encoding="utf-8")) if path.exists() else {}


def settings_files(name, folder):
    """Every settings file in a folder of a set, such as compare/, as {file name without .toml: dict}."""
    return {path.stem: tomllib.loads(path.read_text(encoding="utf-8")) for path in sorted((settings_folder(name) / folder).glob("*.toml"))}


# ----------------------------------------------------------------------------- results

def results(settings, step):
    """Where a step saves what it made with a settings set."""
    return PROCESSED / settings / step


def plain(value):
    """A record as plain JSON values: dataclasses become objects and NaN (no bound) becomes null."""
    if dataclasses.is_dataclass(value):
        value = dataclasses.asdict(value)
    if isinstance(value, dict):
        return {key: plain(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [plain(item) for item in value]
    return None if isinstance(value, float) and np.isnan(value) else value


def write(path, result, record):
    """Save a result, a table or {name: table} for several, at path (without a suffix), and next to it path.json with record, saying how it was made."""
    if isinstance(result, dict):
        path.mkdir(parents=True, exist_ok=True)
        for name, table in result.items():
            table.to_parquet(path / f"{name}.parquet", compression="zstd")
    else:
        path.parent.mkdir(parents=True, exist_ok=True)
        result.to_parquet(path.with_suffix(".parquet"), compression="zstd")
    path.with_suffix(".json").write_text(json.dumps(plain(record), indent=2))


def record(path):
    """The .json saying how the result at path (without a suffix) was made; empty if there is none."""
    path = path.with_suffix(".json")
    return json.loads(path.read_text()) if path.exists() else {}


def sites_of(settings):
    """The sites file a set's results were made with: its own copy for a set loaded from a shared file, otherwise data/sites.csv."""
    loaded = PROCESSED / settings / "sites.csv"
    return loaded if loaded.exists() else SITES


def layer_table(body_id):
    """A body's layer table, indexed by cell_id."""
    path = PROCESSED / "layers" / f"{body_id}.parquet"
    if not path.exists():
        raise FileNotFoundError(f"no {body_id} table yet: python -m analog.engine layers --bodies {body_id}")
    return pd.read_parquet(path)


def compare_results(settings):
    """Each comparison's results of a settings set, per body: {comparison id: {body id: table}}."""
    return {folder.name: {path.stem: pd.read_parquet(path) for path in sorted(folder.glob("*.parquet")) if path.stem != "sites"} for folder in sorted(results(settings, "compare").glob("*")) if folder.is_dir()}
