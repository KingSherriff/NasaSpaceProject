"""The engine's files: where they are, reading and writing settings, and saving and loading results. Everything lives under AnalogEngine/:

    settings/<set>/     the choices a run uses: filters.toml, compare/*.toml, factors.toml, experiments/*.toml. default is the standard set; copy it to try a variant and run with --settings <name>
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

def settings_sets():
    """The names of the settings sets."""
    return sorted(path.name for path in SETTINGS.iterdir() if path.is_dir())


def settings_folder(name):
    """The folder of a settings set."""
    if name not in settings_sets():
        raise FileNotFoundError(f"no settings set called {name}; the sets are {', '.join(settings_sets())}")
    return SETTINGS / name


def read_settings(name, file):
    """One settings file of a set, such as filters.toml, as a dict; empty if the set has no such file."""
    path = settings_folder(name) / file
    return tomllib.loads(path.read_text(encoding="utf-8")) if path.exists() else {}


def settings_files(name, folder):
    """Every settings file in a folder of a set, such as compare/, as {file name without .toml: dict}."""
    return {path.stem: tomllib.loads(path.read_text(encoding="utf-8")) for path in sorted((settings_folder(name) / folder).glob("*.toml"))}


def toml(value):
    """A value as TOML on one line: text, a number, true or false, a list of those, or a table written inline."""
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, (int, float)):
        return str(int(value)) if float(value).is_integer() else repr(float(value))
    if isinstance(value, dict):
        return "{" + ", ".join(f"{key} = {toml(item)}" for key, item in value.items()) + "}"
    if isinstance(value, (list, tuple)):
        return "[" + ", ".join(toml(item) for item in value) + "]"
    return json.dumps(str(value), ensure_ascii=False)


def write_settings(name, file, contents):
    """Write one settings file of a set in the standard layout: one key per line, a list of tables with one table per line. The comment lines at the top of a file that is already there are kept; comments further down are not, so what has to stay belongs in the file's own text (about, note)."""
    path = settings_folder(name) / file
    old = path.read_text(encoding="utf-8").splitlines() if path.exists() else []
    top = "\n".join(old[:next((k for k, line in enumerate(old) if line.strip() and not line.startswith("#")), len(old))]).strip()
    lines = [top, ""] if top else []
    for key, value in contents.items():
        if isinstance(value, list) and value and all(isinstance(item, dict) for item in value):
            lines += [f"{key} = [", *(f"    {toml(item)}," for item in value), "]"]
        else:
            lines.append(f"{key} = {toml(value)}")
    text = "\n".join(lines) + "\n"
    tomllib.loads(text)                                         # never leave a file the engine cannot read
    safely(path, lambda to: to.write_text(text, encoding="utf-8"))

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


def safely(path, write):
    """Write a file as write(a temporary path beside it) and then put it in place in one step, so a run that is cancelled or interrupted leaves the file as it was, never half of a new one."""
    path.parent.mkdir(parents=True, exist_ok=True)
    partial = path.with_name(path.name + ".part")
    write(partial)
    partial.replace(path)


def write(path, result, record):
    """Save a result, a table or {name: table} for several, at path (without a suffix), and next to it path.json with record, saying how it was made."""
    for name, table in (result.items() if isinstance(result, dict) else [(None, result)]):
        safely(path / f"{name}.parquet" if name else path.with_suffix(".parquet"), lambda to: table.to_parquet(to, compression="zstd"))
    safely(path.with_suffix(".json"), lambda to: to.write_text(json.dumps(plain(record), indent=2)))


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


def layer_tables():
    """The layer table of every body that has one, as {body id: table}."""
    return {path.stem: pd.read_parquet(path) for path in sorted((PROCESSED / "layers").glob("*.parquet"))}


def compare_results(settings):
    """Each comparison's results of a settings set, per body: {comparison id: {body id: table}}."""
    return {folder.name: {path.stem: pd.read_parquet(path) for path in sorted(folder.glob("*.parquet")) if path.stem != "sites"} for folder in sorted(results(settings, "compare").glob("*")) if folder.is_dir()}
