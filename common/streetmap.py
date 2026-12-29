"""Draw the map of a city from OpenStreetMap. The scripts cities/<city>/map.py run it with uv, because it needs httpx.

places.json of the city: `schools` has positions [lat, lon] of the addresses that OpenStreetMap does not have,
`labels` has names of parts of the city [name, lat, lon].
"""

import argparse
import hashlib
import json
import math
import re
import time
from collections import defaultdict
from pathlib import Path

import httpx

from common.egov import street_key
from common.geo import simplify, simplify_ring

OVERPASS = "https://overpass-api.de/api/interpreter"
WIDTH = 1000
BUSY = {429, 502, 503, 504}


class Canvas:
    def __init__(self, west: float, east: float, south: float, north: float):
        self.west, self.north = west, north
        self.x = WIDTH / (east - west)
        self.y = self.x / math.cos(math.radians((south + north) / 2))
        self.height = round((north - south) * self.y)

    def project(self, lat: float, lon: float) -> tuple[int, int]:
        return round((lon - self.west) * self.x), round((self.north - lat) * self.y)

    def inside(self, point: tuple[int, int]) -> bool:
        return 0 <= point[0] <= WIDTH and 0 <= point[1] <= self.height

    def lines(self, ways: list[list[dict]]) -> str:
        out = []
        for way in ways:
            points = [self.project(p["lat"], p["lon"]) for p in way]
            if any(map(self.inside, points)):
                points = simplify(points, 1.0)
                if len(set(points)) > 1:
                    out.append("M" + "L".join(f"{x} {y}" for x, y in points))
        return "".join(out)

    def areas(self, items: list[dict], smallest: int = 60) -> str:
        """Closed shapes. Small ones are left out."""
        out = []
        for item in items:
            rings = [item["geometry"]] if "geometry" in item else [m["geometry"] for m in item.get("members", []) if m.get("role") == "outer" and "geometry" in m]
            for ring in rings:
                points = simplify_ring([self.project(p["lat"], p["lon"]) for p in ring], 1.5)
                size = abs(sum(ax * by - bx * ay for (ax, ay), (bx, by) in zip(points, points[1:] + points[:1]))) / 2
                if size > smallest and any(map(self.inside, points)):
                    out.append("M" + "L".join(f"{x} {y}" for x, y in points) + "Z")
        return "".join(out)


def house(address: str) -> tuple[str, str]:
    """(street, number) of an address such as "Ulica Ružindolská 3185/4". The number is empty when the address has none."""
    found = re.fullmatch(r"(.*?)\s*(\d+\s?[A-Za-z]?(?:/\w+)?)", address)
    if not found:
        return street_key(address), ""
    street, number = found.groups()
    return street_key(street), number if re.search(r"/[A-Z]$", number) else number.split("/")[-1].replace(" ", "")


def asker(area: int, raw: Path, stored: bool, insecure: bool):
    """Ask OpenStreetMap about the municipality. Answers are kept in data/raw/, so that --stored draws without a download."""
    def ask(query: str) -> list[dict]:
        kept = raw / f"osm-{hashlib.sha1(query.encode()).hexdigest()[:10]}.json"
        if not stored:
            data = {"data": f"[out:json][timeout:120];area({3600000000 + area})->.a;({query});out tags center geom;"}
            for attempt in range(8):
                answer = httpx.post(OVERPASS, data=data, timeout=180, verify=not insecure, headers={"User-Agent": "byvanie (samosprava.data.opravy@gmail.com)"})
                if answer.status_code not in BUSY:
                    break
                time.sleep(20 * (attempt + 1))  # the server allows only a few questions at once
            kept.write_bytes(answer.raise_for_status().content)
        return json.loads(kept.read_text("utf-8"))["elements"]
    return ask


def draw(folder: Path, area: int, west: float, east: float, south: float, north: float) -> None:
    """Write map.json. area is the relation of the municipality in OpenStreetMap."""
    parser = argparse.ArgumentParser()
    parser.add_argument("--stored", action="store_true", help="use the answers in data/raw/ instead of a download")
    parser.add_argument("--insecure", action="store_true", help="skip TLS verification if the local clock is skewed")
    args = parser.parse_args()
    raw = folder.parents[1] / "data" / "raw" / folder.name
    raw.mkdir(parents=True, exist_ok=True)
    ask, canvas = asker(area, raw, args.stored, args.insecure), Canvas(west, east, south, north)

    streets, rest, rail, main_roads = defaultdict(list), [], [], []
    for way in ask('way(area.a)["highway"]["name"];way(area.a)["highway"~"^(motorway|trunk|primary|secondary|tertiary|residential|unclassified)$"];'
                   'way(area.a)["railway"="rail"][!"service"];'):
        tags = way["tags"]
        if tags.get("highway") in ("motorway", "trunk", "primary", "secondary"):
            main_roads.append(way["geometry"])
        if "railway" in tags:
            rail.append(way["geometry"])
        elif "name" in tags:
            streets[street_key(tags["name"])].append(way["geometry"])
        else:
            rest.append(way["geometry"])
    ground = defaultdict(list)
    for item in ask('way(area.a)["landuse"~"^(residential|commercial|retail|industrial)$"];relation(area.a)["landuse"~"^(residential|commercial|retail|industrial)$"];'
                    'way(area.a)["leisure"="park"];way(area.a)["landuse"="forest"];relation(area.a)["landuse"="forest"];way(area.a)["natural"~"^(water|wood)$"];relation(area.a)["natural"~"^(water|wood)$"];'):
        tags = item["tags"]
        kind = "water" if tags.get("natural") == "water" else "green" if tags.get("landuse") in (None, "forest") else "homes" if tags["landuse"] == "residential" else "work"
        ground[kind].append(item)
    numbers = {}
    for item in ask('nwr(area.a)["addr:street"]["addr:housenumber"];'):
        tags, at = item["tags"], item.get("center") or item
        if "lat" not in at:
            bounds = item["bounds"]
            at = {"lat": (bounds["minlat"] + bounds["maxlat"]) / 2, "lon": (bounds["minlon"] + bounds["maxlon"]) / 2}
        number = tags.get("addr:streetnumber") or tags["addr:housenumber"].split("/")[-1]
        numbers.setdefault((street_key(tags["addr:street"]), number.replace(" ", "")), [at["lat"], at["lon"]])

    places = json.loads((folder / "places.json").read_text("utf-8"))
    schools, missing, outside = {}, [], []
    data = json.loads((folder / "schools.json").read_text("utf-8"))
    for school in data["kindergartens"] + data["primary"]:
        address = school["address"]
        at = places["schools"].get(address) or numbers.get(house(address))
        if not at:
            missing.append(address)
            continue
        schools[address] = canvas.project(*at)
        if not canvas.inside(schools[address]):
            outside.append(address)
    if missing:
        raise SystemExit(f"add these addresses to `schools` in places.json: {missing}")
    if outside:
        raise SystemExit(f"these schools are outside of the map, make it larger: {outside}")
    result = {
        "width": WIDTH, "height": canvas.height, "rest": canvas.lines(rest), "rail": canvas.lines(rail), "main": canvas.lines(main_roads),
        "ground": {kind: canvas.areas(ground[kind]) for kind in ("work", "homes", "green", "water")},
        "streets": {name: d for name, ways in sorted(streets.items()) if (d := canvas.lines(ways))}, "schools": schools,
        "labels": [[name, *canvas.project(lat, lon)] for name, lat, lon in places["labels"]],
    }
    (folder / "map.json").write_text(json.dumps(result, ensure_ascii=False, indent=0) + "\n", encoding="utf-8", newline="\n")
    print(f"{len(result['streets'])} streets, {len(schools)} schools, height {canvas.height}, {(folder / 'map.json').stat().st_size:,} bytes")
