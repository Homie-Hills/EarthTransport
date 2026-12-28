"""Run the separate catalogue and track-distance checks against national extracts."""
import os
import sys
from pathlib import Path

root=Path(__file__).resolve().parent
cache=Path(os.environ["LOCALAPPDATA"])/"EarthTransport/BuildLV/west-cache"
sys.path.insert(0,str(root.parent/"central/tests"))
import catalog
import rail_sources

if __name__=="__main__":
    trial="--trial" in sys.argv
    tags=["PL","CZ","SK"]+([] if trial else ["DE"])
    rail_sources.EXTRACTS.clear()
    rail_sources.EXTRACTS.update({t:t for t in tags})
    results=cache/"trial" if trial else root/"results"
    data=cache/"trial" if trial else root/"data"
    sys.argv=[__file__,str(cache),"--network",str(data/"network.json"),"--output",
              str(results/"catalog.json"),"--omissions",str(results/"unmatched.csv")]
    raise SystemExit(catalog.main())
