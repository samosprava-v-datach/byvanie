# /// script
# requires-python = ">=3.11"
# dependencies = ["httpx"]
# ///
"""Write map.json: streets of Žilina and positions of schools. Map data: OpenStreetMap contributors, ODbL.

Run it when streets or schools change: uv run cities/zilina/map.py
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from common.streetmap import draw  # noqa: E402

if __name__ == "__main__":
    draw(Path(__file__).resolve().parent, area=1859537, west=18.668, east=18.830, south=49.174, north=49.267)
