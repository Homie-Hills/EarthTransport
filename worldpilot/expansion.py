"""International validation panel. Reuse the five original extracts as controls."""

import sys
from concurrent.futures import ThreadPoolExecutor

import sources

NEW = {
    "AM": "asia/armenia",
    "PA": "central-america/panama",
    "US-RI": "north-america/us/rhode-island",
    "SZ": "africa/swaziland",
    "TN": "africa/tunisia",
    "EC": "south-america/ecuador",
    "LK": "asia/sri-lanka",
}
sources.regions.update(NEW)
if __name__ == "__main__":
    with ThreadPoolExecutor(2) as pool:
        list(pool.map(sources.fetch, sys.argv[1:] or NEW))
