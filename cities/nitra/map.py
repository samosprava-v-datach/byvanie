# /// script
# requires-python = ">=3.11"
# dependencies = ["httpx", "pyproj", "pyshp", "shapely>=2.1"]
# ///
"""Write map.json: parts of Nitra, streets and positions of schools.

Run it when schools change: uv run cities/nitra/map.py
Map data: OpenStreetMap contributors, ODbL. Borders: Register of basic settlement units, Slovak Environment Agency,
CC BY 4.0. The open file has the state of 2010, its units have the same codes as in the census of 2021.
"""

import io
import json
import sys
import zipfile
from collections import defaultdict
from pathlib import Path

import httpx
import shapefile
import shapely
from pyproj import Transformer

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from common.egov import street_key  # noqa: E402
from common.streetmap import WIDTH, Canvas, draw  # noqa: E402

UNITS = "https://data.slovensko.sk/download?id=1617e078-c801-4a0e-8abf-c061d530164b"
MUNICIPALITY = 500011
BOUNDS = {"west": 17.985, "east": 18.155, "south": 48.255, "north": 48.365}


def parts(archive: bytes, canvas: Canvas) -> dict[str, str]:
    """Borders of the parts of the city, joined from their settlement units."""
    files = zipfile.ZipFile(io.BytesIO(archive))
    member = lambda kind: io.BytesIO(files.read(f"zsj_diely.{kind}"))
    to_degrees = Transformer.from_crs(5514, 4326, always_xy=True).transform

    def project(x, y):
        lon, lat = to_degrees(x, y)
        return (lon - canvas.west) * canvas.x, (canvas.north - lat) * canvas.y

    units = defaultdict(list)
    with shapefile.Reader(shp=member("shp"), shx=member("shx"), dbf=member("dbf"), encoding="cp1250") as reader:
        for i, record in enumerate(reader.iterRecords(fields=["IC_ZUJ", "NAZ_CO"])):
            if record["IC_ZUJ"] == MUNICIPALITY:
                units[record["NAZ_CO"]].append(shapely.geometry.shape(reader.shape(i)))
    joined = [shapely.transform(shapely.union_all(shapes), project, interleaved=False) for shapes in units.values()]
    result = {}
    for name, shape in zip(units, shapely.coverage_simplify(joined, 1.5)):  # neighbours keep the same border
        rings = [ring for polygon in shapely.get_parts(shape) for ring in (polygon.exterior, *polygon.interiors)]
        result[street_key(name)] = "".join("M" + "L".join(f"{round(x)} {round(y)}" for x, y in ring.coords[:-1]) + "Z" for ring in rings)
    return result


if __name__ == "__main__":
    folder = Path(__file__).resolve().parent
    draw(folder, area=2210192, **BOUNDS)
    stored = folder.parents[1] / "data" / "raw" / folder.name / "units.zip"
    if "--stored" not in sys.argv:
        answer = httpx.get(UNITS, timeout=180, follow_redirects=True, verify="--insecure" not in sys.argv)
        stored.write_bytes(answer.raise_for_status().content)
    out = folder / "map.json"
    drawn = json.loads(out.read_text("utf-8"))
    drawn["rest"] += "".join(drawn["streets"].values())  # streets only show the way here, the shares belong to the parts
    drawn |= {"areas": True, "streets": parts(stored.read_bytes(), Canvas(**BOUNDS))}
    listed = {street_key(row[0]) for row in json.loads((folder / "housing.json").read_text("utf-8"))["streets"]["listed"]}
    if lost := listed - drawn["streets"].keys():
        raise SystemExit(f"no borders of: {', '.join(sorted(lost))}")
    out.write_text(json.dumps(drawn, ensure_ascii=False, indent=0) + "\n", encoding="utf-8", newline="\n")
    print(f"{len(drawn['streets'])} parts of the city, {WIDTH} x {drawn['height']}")
