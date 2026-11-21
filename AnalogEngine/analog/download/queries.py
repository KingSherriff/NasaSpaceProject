"""Files built from web service queries, for datasets published as a service rather than as files: files=Query(make, name), where make(report) returns the file's contents."""
import io
import re
import csv
import html
import requests
from .dataset import STOP, Cancelled


def volcanoes(report):
    """Smithsonian GVP Holocene volcanoes from their WFS, as CSV."""
    wfs = "https://webservices.volcano.si.edu/geoserver/GVP-VOTW/wfs"
    capabilities = requests.get(wfs, params={"service": "WFS", "request": "GetCapabilities"}, timeout=60).text
    layers = [name for name in re.findall(r"<(?:wfs:)?Name>([^<]+)</(?:wfs:)?Name>", capabilities) if "holocene" in name.lower() and "volcan" in name.lower()]
    if not layers:
        raise RuntimeError("the GVP WFS has no Holocene volcano layer")
    report(f"requesting {layers[0]}")
    response = requests.get(wfs, params={"service": "WFS", "version": "1.0.0", "request": "GetFeature", "typeName": layers[0], "outputFormat": "csv"}, timeout=120)
    response.raise_for_status()
    if response.text.lstrip().startswith("<"):
        raise RuntimeError("the GVP WFS returned an error instead of CSV: " + response.text[:300])
    return response.content


def earth_craters(report):
    """Impact structures on Earth from Wikidata (CC0): instances of "impact crater" (Q55818), as CSV."""
    query = """
    SELECT ?item ?itemLabel ?lat ?lon ?diam WHERE {
      ?item wdt:P31/wdt:P279* wd:Q55818 ; p:P625/psv:P625 ?c .
      ?c wikibase:geoGlobe wd:Q2 ; wikibase:geoLatitude ?lat ; wikibase:geoLongitude ?lon .
      OPTIONAL { ?item wdt:P2386 ?diam }
      SERVICE wikibase:label { bd:serviceParam wikibase:language "en" }
    }"""
    report("querying Wikidata")
    response = requests.get("https://query.wikidata.org/sparql", params={"query": query}, timeout=120, headers={"Accept": "text/csv", "User-Agent": "analog-finder-hackathon/0.1"})
    response.raise_for_status()
    return response.content


def mars_craters(report):
    """Robbins & Hynek 2012 Mars crater database from the USGS OGC API, read page by page until a page comes back empty, as CSV."""
    url = "https://astrogeology.usgs.gov/pygeoapi/collections/mars/robbinsv1/items"
    rows = ["craterid,lat,lon_e,diamkm"]
    while True:
        if STOP.is_set():
            raise Cancelled
        page = requests.get(url, params={"f": "json", "limit": 10000, "offset": len(rows) - 1}, timeout=120)
        page.raise_for_status()
        craters = [feature["properties"] for feature in page.json()["features"]]
        if not craters:
            return "\n".join(rows).encode()
        rows += [f"{c['craterid']},{c['lat']},{c['lon_e']},{c['diamkm']}" for c in craters]
        report(f"{len(rows) - 1:,} craters")


def moon_pits(report):
    """LROC Lunar Pit Atlas: the atlas's table of pits (host feature, name, position, diameters), as CSV. The atlas publishes no data file, so this reads its HTML table."""
    report("reading the LROC pit atlas")
    page = requests.get("https://lroc.im-ldi.com/atlases/pits/list", timeout=120)
    page.raise_for_status()
    rows = [[html.unescape(re.sub(r"<[^>]+>|\s+", " ", cell)).strip() for cell in re.findall(r"(?is)<t[dh][^>]*>(.*?)</t[dh]>", row)] for row in re.findall(r"(?is)<tr[^>]*>(.*?)</tr>", page.text)]
    if len(rows) < 2:
        raise RuntimeError("the LROC pit atlas page no longer has a table of pits")
    out = io.StringIO()
    csv.writer(out).writerows(rows)
    return out.getvalue().encode()
