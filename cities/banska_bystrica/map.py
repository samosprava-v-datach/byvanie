# /// script
# requires-python = ">=3.11"
# dependencies = ["httpx"]
# ///
"""Write map.json: streets of Banská Bystrica and positions of schools. Map data: OpenStreetMap contributors, ODbL.

Run it when streets or schools change: uv run cities/banska_bystrica/map.py
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from common.streetmap import draw  # noqa: E402

if __name__ == "__main__":
    draw(Path(__file__).resolve().parent, area=2265296, west=19.085, east=19.23, south=48.672, north=48.796)
