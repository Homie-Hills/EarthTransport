"""Compare two saved FullCheck exports on exactly the same mapped sections."""
import csv
import json
import math
import sys
from pathlib import Path

import numpy as np
import shapely as sh


def load(base):
    def read(file):
        return json.loads((base / file).read_text(encoding='utf8'))
    built = read('audit/actual.json')
    traces = read('traces.json')
    with (base / 'audit/sections.csv').open(encoding='utf-8-sig') as stream:
        sections = {r['id']: r for r in csv.DictReader(stream)}
    return built, traces, sections


def offsets(path, reference):
    line = sh.LineString(path)
    points = sh.line_interpolate_point(line, np.linspace(0, line.length, 1 + max(1, math.ceil(line.length / 4))))
    return sh.distance(points, sh.LineString(reference))


def stats(values):
    return dict(mean=round(float(values.mean()), 2), median=round(float(np.median(values)), 2),
                p95=round(float(np.percentile(values, 95)), 2), maximum=round(float(values.max()), 2),
                within20=round(float((values <= 20).mean() * 100), 2))


def compare(first, second, output):
    old, original, a = load(first)
    new, revised, b = load(second)
    assert a.keys() == b.keys()
    all_old, all_new, changes = [], [], []
    for key, row in a.items():
        reference = original[row['key']]
        assert np.allclose(reference, revised[b[key]['key']], rtol=0, atol=0.01)
        assert (row['station_a'], row['station_b']) == (b[key]['station_a'], b[key]['station_b'])
        if key not in old or key not in new:
            continue
        before, after = offsets(old[key], reference), offsets(new[key], reference)
        all_old.append(before)
        all_new.append(after)
        changes.append(dict(id=key, station_a=row['station_a'], station_b=row['station_b'],
                            first=round(float(before.mean()), 2), revised=round(float(after.mean()), 2),
                            change=round(float(after.mean() - before.mean()), 2)))
    changes.sort(key=lambda r: -r['change'])
    output.mkdir(parents=True, exist_ok=True)
    with (output / 'comparison.csv').open('w', encoding='utf-8-sig', newline='') as f:
        writer = csv.DictWriter(f, fieldnames=list(changes[0]))
        writer.writeheader()
        writer.writerows(changes)
    result = dict(shared=len(changes), first=stats(np.concatenate(all_old)), revised=stats(np.concatenate(all_new)),
                  closer_by_over_one_block=sum(row['change'] < -1 for row in changes),
                  farther_by_over_one_block=sum(row['change'] > 1 for row in changes))
    (output / 'comparison.json').write_text(json.dumps(result, indent=2), encoding='utf8')
    print(json.dumps(result))


if __name__ == '__main__':
    compare(*map(Path, sys.argv[1:]))
