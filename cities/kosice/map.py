# /// script
# requires-python = ">=3.11"
# dependencies = ["httpx"]
# ///
"""Write map.json: shapes of the 22 boroughs of Košice and the river Hornád.

Borders: Mesto Košice, Geodetický a kartografický ústav Bratislava (Administratívne hranice, CC BY 4.0).
River: OpenStreetMap contributors (ODbL).
"""

import argparse
import json
import math
import sys
import time
from pathlib import Path

import httpx

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from cities.kosice.collect import BOROUGHS, RAW, layer  # noqa: E402
from common.geo import simplify, simplify_ring  # noqa: E402

OUT = Path(__file__).resolve().parent / "map.json"
OVERPASS = "https://overpass-api.de/api/interpreter"
BUSY = {429, 502, 503, 504}
WIDTH = 1000
HEADERS = {"User-Agent": "byvanie (samosprava.data.opravy@gmail.com)"}

Point = tuple[int, int]


def area_and_centre(points: list[Point]) -> tuple[float, Point]:
    """Area of a closed ring and its centre of gravity."""
    area = cx = cy = 0.0
    for (x0, y0), (x1, y1) in zip(points, points[1:] + points[:1]):
        cross = x0 * y1 - x1 * y0
        area += cross
        cx += (x0 + x1) * cross
        cy += (y0 + y1) * cross
    return abs(area) / 2, (round(cx / (3 * area)), round(cy / (3 * area)))


def path(points: list[Point]) -> str:
    return "M" + "L".join(f"{x} {y}" for x, y in points)


def ask_river(client: httpx.Client, box: str) -> bytes:
    query = f'[out:json][timeout:60];way["waterway"="river"]["name"="Hornád"]({box});out geom;'
    for attempt in range(8):
        answer = client.post(OVERPASS, data={"data": query}, headers=HEADERS)
        if answer.status_code not in BUSY:
            break
        time.sleep(20 * (attempt + 1))  # the server allows only a few questions at once
    return answer.raise_for_status().content


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--stored", action="store_true", help="use the files in data/raw/kosice/ instead of a download")
    parser.add_argument("--insecure", action="store_true", help="skip TLS verification if the local clock is skewed")
    args = parser.parse_args()
    RAW.mkdir(parents=True, exist_ok=True)

    with httpx.Client(timeout=120, follow_redirects=True, verify=not args.insecure) as client:
        def get(name: str, download) -> dict:
            if not args.stored:
                (RAW / name).write_bytes(download())
            return json.loads((RAW / name).read_text("utf-8"))

        shapes = get("shapes.json", lambda: client.get(layer(returnGeometry="true", outSR="4326"), headers=HEADERS).raise_for_status().content)["features"]
        if len(shapes) != BOROUGHS:
            raise SystemExit(f"expected {BOROUGHS} boroughs, got {len(shapes)}")
        lon, lat = zip(*(point for f in shapes for ring in f["geometry"]["rings"] for point in ring))
        pad_lon, pad_lat = (max(lon) - min(lon)) * 0.03, (max(lat) - min(lat)) * 0.03
        west, east, south, north = min(lon) - pad_lon, max(lon) + pad_lon, min(lat) - pad_lat, max(lat) + pad_lat
        river = get("river.json", lambda: ask_river(client, f"{south:.4f},{west:.4f},{north:.4f},{east:.4f}"))["elements"]

    scale_x = WIDTH / (east - west)
    scale_y = scale_x / math.cos(math.radians((south + north) / 2))

    def project(lat: float, lon: float) -> Point:
        return round((lon - west) * scale_x), round((north - lat) * scale_y)

    districts = {}
    for f in shapes:
        rings = [simplify_ring([project(lat, lon) for lon, lat in ring], 0.8) for ring in f["geometry"]["rings"]]
        rings = [ring for ring in rings if len(set(ring)) > 2]
        districts[str(int(f["attributes"]["IDN4"]))] = {
            "d": "".join(path(ring) + "Z" for ring in rings),
            "label": max(map(area_and_centre, rings))[1],
        }
    lines = [simplify([project(p["lat"], p["lon"]) for p in way["geometry"]], 0.8) for way in river]
    if not lines:
        raise SystemExit("OpenStreetMap has no river Hornád here")
    result = {"width": WIDTH, "height": round((north - south) * scale_y), "river": "".join(map(path, lines)), "districts": districts}
    OUT.write_text(json.dumps(result, ensure_ascii=False, indent=0) + "\n", encoding="utf-8", newline="\n")
    print(f"{len(districts)} boroughs, height {result['height']}, river {len(lines)} ways, {OUT.stat().st_size:,} bytes")


if __name__ == "__main__":
    main()
