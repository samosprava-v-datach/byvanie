# /// script
# requires-python = ">=3.11"
# dependencies = ["httpx"]
# ///
"""Write map.json: streets of Trenčín and positions of schools. Map data: OpenStreetMap contributors, ODbL.

Run it when streets or schools change: uv run cities/trencin/map.py
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from common.streetmap import draw  # noqa: E402

if __name__ == "__main__":
    draw(Path(__file__).resolve().parent, area=1799254, west=17.983, east=18.110, south=48.848, north=48.925)
