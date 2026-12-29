# /// script
# requires-python = ">=3.11"
# dependencies = ["httpx"]
# ///
"""Write map.json: streets of Prešov and positions of schools. Map data: OpenStreetMap contributors, ODbL.

Run it when streets or schools change: uv run cities/presov/map.py
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from common.streetmap import draw  # noqa: E402

if __name__ == "__main__":
    draw(Path(__file__).resolve().parent, area=2320257, west=21.166, east=21.300, south=48.953, north=49.042)
