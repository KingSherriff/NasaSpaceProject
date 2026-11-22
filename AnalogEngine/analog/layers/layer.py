"""The standard description of a layer. A layer is a concept (Terrain, Temperature, Points of interest, ...) made of functions the user switches on and off (Temperature: air, surface). Data sources plug into functions: a source names the download it reads and the reader for it, and belongs to that download's body. More sources make a function available on more bodies, or give the user another source to pick.

Statistics are the user's choice: every function precomputes the standard set for its kind of values (FIELD_STATS or POINT_STATS, plus any extra it names). Other statistics need adding here and a rebuild.
"""
from typing import Callable
from dataclasses import dataclass
from .readers import Dem, Raster
from .methods import terrain, finish, field_stats, raster_stats, point_stats
from ..download import DATASETS


FIELD_STATS = ("mean", "min", "max", "p10", "p50", "p90")        # of the measured values that fall in a cell
POINT_STATS = ("distance", "count")                              # km from the cell's center to the nearest point, and points in the cell


@dataclass(frozen=True)
class Source:
    dataset: str                    # id of a download in analog.download; the source belongs to that download's body
    read: Callable | None = None    # reader from readers.py; None for a known source that has no reader yet
    derive: str = ""                # worked out from an elevation model before statistics: "slope" or "roughness" (elevation itself when empty)

    @property
    def body(self):
        return DATASETS[self.dataset].body

    @property
    def downloaded(self):
        return DATASETS[self.dataset].have() >= DATASETS[self.dataset].files.count


@dataclass(frozen=True)
class Function:
    id: str
    name: str
    unit: str
    values: str                 # "field" (measured values) or "points" (positions of things)
    sources: list               # in order of preference within each body: the first downloaded one with a reader is the default
    extra_stats: tuple = ()     # precomputed on top of the standard set, such as relief for elevation

    @property
    def stats(self):
        return (FIELD_STATS if self.values == "field" else POINT_STATS) + self.extra_stats

    def sources_for(self, body):
        return [source for source in self.sources if source.body == body.id]

    def source_for(self, body, picked=""):
        """The source this function uses on a body: the picked one (a dataset id) if it belongs to this body, otherwise the first downloaded one with a reader. None if there is none."""
        sources = self.sources_for(body)
        source = next((source for source in sources if source.dataset == picked), None)
        if source and not source.read:
            raise RuntimeError(f"{picked} has no reader yet")
        if source and not source.downloaded:
            raise RuntimeError(f"{picked} is not downloaded: python -m analog.download.downloads {picked}")
        return source or next((source for source in sources if source.read and source.downloaded), None)

    def missing(self, body):
        """Why this function stays empty on a body: the sources that would fill it once downloaded, and the known ones without a reader yet."""
        readable = [source.dataset for source in self.sources_for(body) if source.read]
        unread = [source.dataset for source in self.sources_for(body) if not source.read]
        reasons = [f"download {' or '.join(readable)} (python -m analog.download.downloads {readable[0]})"] if readable else []
        reasons += [f"no reader yet for {', '.join(unread)}"] if unread else []
        return "empty: " + "; ".join(reasons)

    def compute(self, source, body, passes):
        """Statistics per cell of this function from one of its sources. passes keeps each elevation model's single pass, which gives every terrain function at once."""
        data = source.read(DATASETS[source.dataset], body)
        if isinstance(data, Dem):
            if source.dataset not in passes:
                passes[source.dataset] = terrain(data, body)
            return finish(passes[source.dataset][source.derive or "elevation"], self.stats)
        if isinstance(data, Raster):
            return raster_stats(data, body, self.stats)
        if self.values == "points":
            return point_stats(data, body, self.stats)
        return field_stats(data, body, self.stats)


@dataclass(frozen=True)
class Layer:
    id: str
    name: str
    about: str
    functions: list
