"""Reserve unique station exits, then resolve native layout clearance in projected blocks."""

import math
from collections import defaultdict

import numpy as np
from rail import ll, xy
from scipy.optimize import Bounds, LinearConstraint, milp
from scipy.sparse import coo_matrix
from scipy.spatial import cKDTree


# The first pair is west/east and the second is north/south.
def place(S, segments, base, *, iterations=120, check_cycles=False, compact=False):
    keys = list(S)
    active = {t["old"]["uid"] for t in S.values() if "old" in t}
    for s in base:
        if s["country"] == "PL" and s["uid"] not in active:
            keys.append("fixed-" + s["uid"])
    ix = {k: i for i, k in enumerate(keys)}
    old = {s["uid"]: s for s in base}
    rows = [S[k] if k in S else {"old": old[k[6:]]} for k in keys]
    pairs = np.array([(ix[u], ix[v]) for u, v, *_ in segments], dtype=int)
    pos = np.array([xy(t["old"]["build"]) if "old" in t else t["p"] for t in rows])
    original = pos.copy()
    mass = np.array([0 if "old" in t else 1 if t["kind"] not in ("loop", "border") else 2.5 for t in rows])

    def separate(distance):
        for i, j in sorted(cKDTree(pos).query_pairs(distance)):
            if not mass[i] + mass[j]:
                continue
            d = pos[j] - pos[i]
            q = math.hypot(*d)
            d = d / q if q > 1e-5 else np.array([1.0, 0.0])
            d *= (distance - q) / (mass[i] + mass[j])
            pos[i] -= d * mass[i]
            pos[j] += d * mass[j]

    for _ in range(12):
        separate(126 if compact else 170)
    pin = {"Białystok": {0, 1}, "PL · 50": {1}, "Papiernia": {0}, "Suwałki": {0}}
    incidence = defaultdict(list)
    used = defaultdict(list)
    cost = []
    allowed = []
    constraints = []
    for k, (a, b) in enumerate(pairs):
        for idx in (a, b):
            incidence[idx].append(k)
        delta = pos[b] - pos[a]
        length = max(1, math.hypot(*delta))
        choices = []
        for code in range(4):
            axis = code // 2
            along = delta[axis] * (1 if code % 2 else -1)
            ok = True
            for i, port in ((a, code), (b, code ^ 1)):
                if "old" in rows[i]:
                    name = rows[i]["old"]["name"]
                    if name not in pin:
                        raise ValueError(("unknown anchor", name))
                    if port not in pin[name]:
                        ok = False
            price = (
                (1 - along / length) * 20
                + max(0, (125 if compact else 163) - along)
                + max(0, 85 - along) * 2
                + max(0, -along) * 6
            )
            if code // 2 and len(incidence[a]) == 1:
                price += 0.01
            idx = len(cost)
            cost.append(price)
            allowed.append(int(ok))
            choices.append(idx)
            used[a, code].append(idx)
            used[b, code ^ 1].append(idx)
        constraints.append((choices, 1))
    for choices in used.values():
        if len(choices) > 1:
            constraints.append((choices, 0))
    upper = [1] * len(constraints)
    while True:
        ii, jj = zip(*[(i, k) for i, (choice, _) in enumerate(constraints) for k in choice])
        m = coo_matrix((np.ones(len(ii)), (ii, jj)), shape=(len(constraints), len(cost)))
        solver = milp(
            cost,
            integrality=1,
            bounds=Bounds(0, allowed),
            constraints=LinearConstraint(m, [v for _, v in constraints], upper),
            options={"time_limit": 45},
        )
        if solver.x is None:
            raise ValueError(solver.message)
        code = solver.x.reshape(-1, 4).argmax(axis=1)
        if not check_cycles:
            break
        # Every site has at most one predecessor and successor per axis.
        # A directed cycle would require a positive gap back to its own start.
        count = len(upper)
        for axis in (0, 1):
            after = {}
            for k, (u, v) in enumerate(pairs):
                if code[k] // 2 != axis:
                    continue
                if code[k] % 2 == 0:
                    u, v = v, u
                after[u] = v, 4 * k + code[k]
            while after:
                node = next(iter(after))
                steps = {}
                while node in after:
                    steps[node] = after[node][1]
                    node = after.pop(node)[0]
                if node in steps:
                    cycle = list(steps.values())[list(steps).index(node) :]
                    constraints.append((cycle, 0))
                    upper.append(len(cycle) - 1)
        if count == len(upper):
            break
    print("Assigned", len(pairs), "port pairs", solver.message, flush=True)
    ports = defaultdict(set)
    for (a, b), c in zip(pairs, code):
        ports[a].add(c)
        ports[b].add(c ^ 1)
    axes = code // 2
    signs = 2 * (code % 2) - 1
    minimum = np.array([178 if max(len(ports[i]), len(ports[j])) == 4 else 164 for i, j in pairs])
    if compact:
        minimum = np.array([148 if max(len(ports[i]), len(ports[j])) == 4 else 125 for i, j in pairs])
    # Resolve the small set of remaining separation constraints repeatedly.
    a, b = pairs.T
    for t in range(iterations):
        if t % 3 == 0:
            separate(122 if compact else 162)
        gaps = minimum - (pos[b, axes] - pos[a, axes]) * signs
        for k in np.flatnonzero(gaps > 0.001):
            i, j = pairs[k]
            x = axes[k]
            delta = (minimum[k] * signs[k] + pos[i, x] - pos[j, x]) / (mass[i] + mass[j])
            pos[i, x] -= mass[i] * delta
            pos[j, x] += mass[j] * delta
        if t % 3 == 0 and t >= 6 and max(gaps) < 0.1:
            break
    gaps = (pos[b, axes] - pos[a, axes]) * signs
    for k in np.flatnonzero(gaps < (111 if compact else 133)):
        raise ValueError(
            ("clearance", gaps[k], [(keys[i], rows[i].get("name"), ports[i], pos[i]) for i in pairs[k]])
        )
    for i, j in cKDTree(pos).query_pairs(105):
        if mass[i] + mass[j] > 0:
            raise ValueError(("nearby centres", rows[i].get("name"), rows[j].get("name"), pos[i], pos[j]))
    shifts = np.linalg.norm(original - pos, axis=1)
    print(
        "shifts",
        np.percentile(shifts, [50, 95, 99, 100]),
        [(rows[i].get("name"), int(shifts[i])) for i in shifts.argsort()[-8:]],
    )
    for i, k in enumerate(keys):
        s = rows[i]
        if "old" in s:
            continue
        p = ports[i]
        s.update(build=ll(pos[i]), coord=ll(s.pop("p")))
        if len(p) >= 3:
            s["compact"] = True
        if (len(p) == 2 and p not in ({0, 1}, {2, 3})) or len(p) == 3:
            vertical = 2 in p and 3 in p
            local = {0: 3, 1: 2, 2: 0, 3: 1} if vertical else dict(enumerate(range(4)))
            q = {local[int(v)] for v in p}
            # Turnouts branch from a through end, or the free end at a corner.
            end = 1 if 0 in q else -1
            if len(p) == 3:
                arm = next(v for v in incidence[i] if axes[v] != int(vertical))
                other = next(j for j in pairs[arm] if i != j)
                end = 1 if pos[other, int(vertical)] > pos[i, int(vertical)] else -1
            s.update(
                micro=True, vertical=vertical, northArm=end if 2 in q else 0, southArm=end if 3 in q else 0
            )

    def uid(k):
        s = S[k]
        return s.get("old", s)["uid"]

    links = []
    for (u, v, path, refs), direction in zip(segments, code):
        if direction % 2 == 0:
            u, v, path = v, u, path[::-1]
        links.append(
            {
                "a": uid(u),
                "b": uid(v),
                "ns": int(direction // 2),
                "trace": list(map(ll, path)),
                "ways": refs,
            }
        )
    return links
