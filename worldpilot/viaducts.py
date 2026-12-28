"""Split pilot bridge records on actual OSM viaduct boundaries before the merge."""

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from adaptive import extract

MIN_LENGTH = 48  # Projected blocks at 1:10, also checked by Crossing.Elevated.


def split(record, refs, ways):
    """Yield ordinary and elevated parts in the original trace direction."""
    index, kind, path = record
    if kind != 2:
        yield record
        return
    trace = list(extract.segments(map(extract.xy, path)))
    offset = 0.0
    for left, right, _, _ in extract.spans(trace, refs, ways):
        if right - left < MIN_LENGTH:
            continue
        if left > offset:
            prefix = extract.clip(trace, offset, left)
            if len(prefix) >= 2:
                yield [index, 2, prefix]
        yield [index, 3, extract.clip(trace, left, right)]
        offset = right
    if not offset:
        yield record
    else:
        end = trace[-1][0] + trace[-1][-1]
        if end > offset:
            tail = extract.clip(trace, offset, end)
            if len(tail) >= 2:
                yield [index, 2, tail]


def promote(new, extra, source):
    """Refine the separate pilot structure list in place. No European records are read."""
    needed = {ref for i, k, _ in extra if k == 2 for ref in new["links"][i]["ways"]}
    ways = {}
    for country in new["countries"]:
        for ref, tags, coords in json.loads((source / (country + ".json")).read_bytes())["rows"]:
            if ref in needed and tags.get("bridge") == "viaduct" and extract.classify(tags) == 2:
                ways[ref] = (3, list(map(extract.xy, coords)), tags.get("name", ""))
    extra[:] = [part for record in extra for part in split(record, new["links"][record[0]]["ways"], ways)]
    return extra
