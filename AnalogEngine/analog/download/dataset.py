"""The standard description of a downloadable dataset (Dataset): what it is, which body it belongs to, who publishes it, and how its files are fetched (files=, one of the kinds below). Every kind knows how to fetch its files into a folder and which of them are already there. Files go to AnalogEngine/data/raw/<folder>/ and anything already on disk is skipped, so every download is safe to re-run.

The datasets themselves are written in definitions/.
"""
import re
import tarfile
import zipfile
import requests
import threading
from pathlib import Path
from datetime import date
from typing import Callable
from urllib.parse import urljoin
from dataclasses import dataclass
from concurrent.futures import ThreadPoolExecutor

RAW = Path(__file__).resolve().parents[2] / "data" / "raw"
STOP = threading.Event()

class Cancelled(Exception):
    pass


def say(text, fraction=None):
    print(text)


def download(url, dest, report=say, session=requests):
    """Stream url to dest unless dest exists. Writes to .part first, so an interrupted download starts over."""
    if STOP.is_set():
        raise Cancelled
    dest = Path(dest)
    if dest.exists():
        return dest
    tmp = dest.with_name(dest.name + ".part")
    with session.get(url, stream=True, timeout=120) as response:
        response.raise_for_status()
        total = int(response.headers.get("Content-Length", 0)) / 1e6
        done = 0
        with open(tmp, "wb") as fh:
            for chunk in response.iter_content(chunk_size=1 << 20):
                if STOP.is_set():
                    raise Cancelled
                fh.write(chunk)
                done += len(chunk) / 1e6
                if total:
                    report(f"{dest.name}: {done:,.0f} of {total:,.0f} MB", done / total)
                else:
                    report(f"{dest.name}: {done:,.0f} MB")
    tmp.replace(dest)
    return dest


def download_all(files, folder, report, session=requests):
    """Download (url, name) pairs into folder, four at a time, reporting how many are done. A single file reports its own progress instead."""
    if len(files) == 1:
        url, name = files[0]
        download(url, folder / name, report, session)
        return
    get = lambda file: download(file[0], folder / file[1], lambda *_: None, session)
    with ThreadPoolExecutor(4) as pool:
        for i, _ in enumerate(pool.map(get, files), start=1):
            report(f"file {i} of {len(files)}", i / len(files))


def unzip(path, folder, report):
    """Unpack a zip, or a tar archive (.tar.gz), into folder."""
    report(f"unzipping {path.name}")
    if tarfile.is_tarfile(path):
        with tarfile.open(path) as archive:
            archive.extractall(folder, filter="data")
        return
    with zipfile.ZipFile(path) as archive:
        archive.extractall(folder)


def mid_months(year):
    """The 15th of every month, for sampling a year of a daily product."""
    return [date(year, month, 15) for month in range(1, 13)]



# ----------------------------------------------------------------------------- ways a dataset's files are fetched
# Each kind knows how to fetch its files into a folder and which of them are already there.

@dataclass
class File:
    """One file from a URL, saved under its own name (or name), and unzipped next to itself if unzip is set."""
    url: str
    name: str = ""
    unzip: bool = False
    count = 1

    @property
    def filename(self):
        return self.name or self.url.rsplit("/", 1)[-1]

    def on_disk(self, folder):
        return [path for path in [folder / self.filename] if path.exists()]

    def fetch(self, folder, report):
        download(self.url, folder / self.filename, report)
        if self.unzip:
            unzip(folder / self.filename, folder, report)


@dataclass
class Files:
    """Several files from known URLs, given as {saved name: url}, each unzipped if unzip is set."""
    urls: dict
    unzip: bool = False

    @property
    def count(self):
        return len(self.urls)

    def on_disk(self, folder):
        return [folder / name for name in self.urls if (folder / name).exists()]

    def fetch(self, folder, report):
        download_all([(url, name) for name, url in self.urls.items()], folder, report)
        if self.unzip:
            for name in self.urls:
                unzip(folder / name, folder, report)


class Listing:
    """Shared by Folder, Figshare and Invenio: every listed file whose name matches pattern. Each says in files() how to list (url, name) pairs."""

    def on_disk(self, folder):
        return sorted(path for path in folder.iterdir() if path.suffix != ".part" and re.fullmatch(self.pattern, path.name))

    def fetch(self, folder, report):
        report("listing files")
        files = [(url, name) for url, name in self.files() if re.fullmatch(self.pattern, name)]
        if not files:
            raise RuntimeError(f"no listed files match {self.pattern}")
        download_all(files, folder, report)


@dataclass
class Folder(Listing):
    """Files linked from a web folder listing."""
    url: str
    pattern: str
    count: int

    def files(self):
        listing = requests.get(self.url, timeout=180)
        listing.raise_for_status()
        urls = {urljoin(self.url, href) for href in re.findall(r"""(?i)href\s*=\s*["']([^"'?#]+)["']""", listing.text)}
        return [(url, url.rsplit("/", 1)[-1]) for url in sorted(urls)]


@dataclass
class Figshare(Listing):
    """Files of a figshare dataset; the Open University's ORDO repository runs on figshare."""
    article: int
    pattern: str
    count: int

    def files(self):
        response = requests.get(f"https://api.figshare.com/v2/articles/{self.article}", timeout=60)
        response.raise_for_status()
        return [(file["download_url"], file["name"]) for file in response.json()["files"]]


@dataclass
class Invenio(Listing):
    """Files of an InvenioRDM record, such as TU Wien's research data repository. record is the record's API URL."""
    record: str
    pattern: str
    count: int

    def files(self):
        response = requests.get(self.record + "/files", timeout=60)
        response.raise_for_status()
        return [(entry["links"]["content"], entry["key"]) for entry in response.json()["entries"]]


@dataclass
class Earthdata:
    """Files found with NASA CMR searches and downloaded with the Earthdata login: every hit of every search. file is a glob for the saved names; zips among them are unzipped next to themselves if unzip is set."""
    file: str
    searches: list
    count: int = 1
    unzip: bool = False

    def on_disk(self, folder):
        return sorted(path for path in folder.glob(self.file) if path.suffix != ".part")

    def fetch(self, folder, report):
        earthaccess = earthdata_login()
        report("searching NASA CMR")
        urls = [hit.data_links()[0] for search in self.searches for hit in earthaccess.search_data(**search)]
        if not urls:
            raise RuntimeError(f"nothing found in NASA CMR for {self.searches}")
        download_all([(url, url.rsplit("/", 1)[-1]) for url in urls], folder, report, session=earthaccess.get_requests_https_session())
        if self.unzip:
            for path in self.on_disk(folder):
                unzip(path, folder, report)


@dataclass
class Query:
    """A file built from a web service query: make(report) returns its contents."""
    make: Callable
    name: str
    count = 1

    def on_disk(self, folder):
        return [path for path in [folder / self.name] if path.exists()]

    def fetch(self, folder, report):
        (folder / self.name).write_bytes(self.make(report))


def earthdata_login():
    """earthaccess, logged in from a saved login or EARTHDATA_* environment variables. Never prompts, so it cannot hang behind the web page."""
    import earthaccess
    for strategy in ("environment", "netrc"):
        try:
            if earthaccess.login(strategy=strategy).authenticated:
                return earthaccess
        except Exception:
            pass
    raise RuntimeError("no working NASA Earthdata login. Set EARTHDATA_USERNAME and EARTHDATA_PASSWORD in the terminal, then start the download again from it")


# ----------------------------------------------------------------------------- datasets

@dataclass
class Dataset:
    id: str
    body: str               # body id in analog.bodies
    name: str
    source: str             # who publishes it
    page: str               # landing page, for checking and citing
    about: str              # what it tells us
    mb: float               # rough download size
    files: File | Files | Folder | Figshare | Invenio | Earthdata | Query
    recommended: bool = False
    folder: str = ""        # under data/raw/; defaults to the id

    @property
    def path(self):
        return RAW / (self.folder or self.id)

    def on_disk(self):
        """This dataset's files that are already downloaded."""
        return self.files.on_disk(self.path) if self.path.exists() else []

    def have(self):
        return len(self.on_disk())
