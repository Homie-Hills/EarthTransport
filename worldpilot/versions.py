"""Resolve the exact mod archive and fingerprint for each independent game trial."""

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent
VERSIONS = json.loads((ROOT / "builds.json").read_bytes())


def trial_files(profile):
    for key, version, comparison in VERSIONS:
        if key in profile:
            folder = "terrain" if key == "Terrain" else "auto"
            return (
                ROOT / ".work" / folder / "dist" / f"earthtransport_{version}.zip",
                ROOT / "results" / comparison,
            )
    raise ValueError(profile)
