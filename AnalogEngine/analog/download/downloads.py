"""Running downloads: one dataset, several in order, or from the command line. The datasets are in definitions/, the way their files are fetched in dataset.py.

Run from AnalogEngine/:
    python -m analog.download.download_ui                            pick datasets in a web page
    python -m analog.download.downloads                              list datasets and what is on disk
    python -m analog.download.downloads etopo moon_lola mars_mola    download those
    python -m analog.download.downloads --recommended                download the recommended set
"""
import argparse
from .dataset import RAW, STOP, Cancelled, Earthdata, say
from .definitions import GROUPS, DATASETS
from ..bodies import BODIES


def fetch(dataset, report=say):
    """Download one dataset unless it is complete, then check that the expected files are there."""
    if dataset.have() >= dataset.files.count:
        return "already on disk"
    dataset.path.mkdir(parents=True, exist_ok=True)
    dataset.files.fetch(dataset.path, report)
    if dataset.have() < dataset.files.count:
        raise RuntimeError(f"finished, but only {dataset.have()} of {dataset.files.count} expected files are in {dataset.path}")
    return "done"


def run(ids, report=say, on_status=print):
    """Download datasets in order. on_status(id, status) gets running / done / already on disk / cancelled / error: <message>. One failure does not stop the rest."""
    STOP.clear()
    for id in ids:
        if STOP.is_set():
            on_status(id, "cancelled")
            continue
        on_status(id, "running")
        try:
            on_status(id, fetch(DATASETS[id], report))
        except Cancelled:
            on_status(id, "cancelled")
        except Exception as error:
            on_status(id, f"error: {error}")


def listing():
    """Every dataset as a plain dict for the web page, in group order, with how many of its files are on disk."""
    return [dict(id=d.id, group=group, body=BODIES[d.body].name, name=d.name, source=d.source, page=d.page, about=d.about, mb=d.mb, recommended=d.recommended, login=isinstance(d.files, Earthdata), have=d.have(), count=d.files.count) for group, datasets in GROUPS.items() for d in datasets]


def main():
    parser = argparse.ArgumentParser(description="Download raw datasets into data/raw/, skipping what is already there.")
    parser.add_argument("ids", nargs="*", metavar="dataset", help=", ".join(DATASETS))
    parser.add_argument("--recommended", action="store_true", help="download the recommended set")
    args = parser.parse_args()

    ids = [d.id for d in DATASETS.values() if d.recommended] if args.recommended else args.ids
    if unknown := [id for id in ids if id not in DATASETS]:
        parser.error(f"unknown dataset {', '.join(unknown)}; choose from {', '.join(DATASETS)}")

    if not ids:
        for group, datasets in GROUPS.items():
            print(group)
            for d in datasets:
                print(f"  {d.id:<22} {BODIES[d.body].name:<6} {d.have():>5}/{d.files.count:<5} {'*' if d.recommended else ' '} {d.name}")
        print(f"\n* recommended. Files go to {RAW}")
        return

    run(ids, report=lambda text, fraction=None: print(f"\r  {text:<70}", end="", flush=True), on_status=lambda id, status: print(f"\r{id:<22} {status:<70}"))


if __name__ == "__main__":
    main()
