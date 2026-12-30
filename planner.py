"""Grid world, planners and the benchmark for the campus robot page.

Pure standard library. The map is hand-authored: a 72 by 48 occupancy grid at
0.5 m per cell, three corridors, twelve rooms, one lobby. Everything measured
here is measured on this map, and the page says so.
"""

import json
import math
import random
import time

W, H = 72, 48
RES_M = 0.5  # metres per cell

ROOMS = [
    # id, English, Arabic, x0, y0, x1, y1, door side ('n' or 's')
    ("library", "Library", "المكتبة", 3, 2, 20, 9, "s"),
    ("laba", "Lab A", "معمل أ", 24, 2, 44, 9, "s"),
    ("labb", "Lab B", "معمل ب", 48, 2, 69, 9, "s"),
    ("lecture", "Lecture hall", "قاعة المحاضرات", 3, 14, 20, 23, "n"),
    ("robotics", "Robotics lab", "معمل الروبوت", 24, 14, 44, 23, "n"),
    ("admin", "Admin", "الإدارة", 48, 14, 69, 23, "n"),
    ("study", "Study room", "غرفة المذاكرة", 3, 28, 20, 37, "n"),
    ("workshop", "Workshop", "الورشة", 24, 28, 44, 37, "n"),
    ("cafe", "Cafeteria", "الكافيتيريا", 48, 28, 69, 37, "n"),
    ("lounge", "Lounge", "الاستراحة", 3, 42, 20, 46, "n"),
    ("store", "Store", "المخزن", 24, 42, 44, 46, "n"),
    ("prayer", "Prayer room", "المصلى", 48, 42, 69, 46, "n"),
]

CORRIDORS = [(10, 13), (24, 27), (38, 41)]


def build_map():
    g = [[1] * W for _ in range(H)]

    def open_rect(x0, y0, x1, y1):
        for y in range(y0, y1 + 1):
            for x in range(x0, x1 + 1):
                if 0 <= x < W and 0 <= y < H:
                    g[y][x] = 0

    for y0, y1 in CORRIDORS:
        open_rect(2, y0, W - 3, y1)
    # two vertical spines joining the corridors
    open_rect(22, 10, 23, 41)
    open_rect(46, 10, 47, 41)

    for rid, _en, _ar, x0, y0, x1, y1, door in ROOMS:
        open_rect(x0, y0, x1, y1)
        mid = (x0 + x1) // 2
        if door == "s":
            g[y1 + 1][mid] = 0
            g[y1 + 1][mid + 1] = 0
        else:
            g[y0 - 1][mid] = 0
            g[y0 - 1][mid + 1] = 0

    # lobby doors to the outside at the bottom
    open_rect(30, 47, 33, 47)
    return g


GRID = build_map()


def free(g, x, y):
    return 0 <= x < W and 0 <= y < H and g[y][x] == 0


NEIGH = [(1, 0, 1.0), (-1, 0, 1.0), (0, 1, 1.0), (0, -1, 1.0),
         (1, 1, math.sqrt(2)), (1, -1, math.sqrt(2)),
         (-1, 1, math.sqrt(2)), (-1, -1, math.sqrt(2))]


def _astar(g, start, goal, use_heuristic=True):
    import heapq
    sx, sy = start
    gx, gy = goal
    if not free(g, sx, sy) or not free(g, gx, gy):
        return None, 0
    openq = [(0.0, 0.0, start)]
    came = {}
    cost = {start: 0.0}
    seen = set()
    expanded = 0
    while openq:
        _f, gc, cur = heapq.heappop(openq)
        if cur in seen:
            continue
        seen.add(cur)
        expanded += 1
        if cur == goal:
            path = [cur]
            while cur in came:
                cur = came[cur]
                path.append(cur)
            path.reverse()
            return path, expanded
        cx, cy = cur
        for dx, dy, step in NEIGH:
            nx, ny = cx + dx, cy + dy
            if not free(g, nx, ny):
                continue
            # no corner cutting through walls
            if dx and dy and (not free(g, cx + dx, cy) or not free(g, cx, cy + dy)):
                continue
            ng = gc + step
            if ng < cost.get((nx, ny), 1e18):
                cost[(nx, ny)] = ng
                came[(nx, ny)] = cur
                if use_heuristic:
                    hx = abs(nx - gx)
                    hy = abs(ny - gy)
                    h = (hx + hy) + (math.sqrt(2) - 2) * min(hx, hy)
                else:
                    h = 0.0
                heapq.heappush(openq, (ng + h, ng, (nx, ny)))
    return None, expanded


def astar(g, start, goal):
    return _astar(g, start, goal, True)


def dijkstra(g, start, goal):
    return _astar(g, start, goal, False)


def path_len(path):
    if not path:
        return 0.0
    total = 0.0
    for a, b in zip(path, path[1:]):
        total += math.hypot(b[0] - a[0], b[1] - a[1])
    return total


def straight(a, b):
    return math.hypot(b[0] - a[0], b[1] - a[1])


def room_cell(rid):
    for r in ROOMS:
        if r[0] == rid:
            x0, y0, x1, y1 = r[3], r[4], r[5], r[6]
            return ((x0 + x1) // 2, (y0 + y1) // 2)
    raise KeyError(rid)


START = (31, 39)


def bench(trials=200, seed=7):
    rnd = random.Random(seed)
    rooms = [r[0] for r in ROOMS]
    lens, ratios, times, exps = [], [], [], []
    dexps, dtimes = [], []
    fails = 0
    for _ in range(trials):
        goal = room_cell(rnd.choice(rooms))
        t0 = time.perf_counter()
        path, exp = astar(GRID, START, goal)
        t1 = time.perf_counter()
        if path is None:
            fails += 1
            continue
        lens.append(path_len(path) * RES_M)
        ratios.append(path_len(path) / max(0.001, straight(START, goal)))
        times.append((t1 - t0) * 1000.0)
        exps.append(exp)
        t0 = time.perf_counter()
        dpath, dexp = dijkstra(GRID, START, goal)
        dtimes.append((time.perf_counter() - t0) * 1000.0)
        dexps.append(dexp)

    # replanning under injected obstacles: same obstacle stream, two behaviours
    replans, no_replan_fail, replan_fail = [], 0, 0
    runs = 60
    for run_i in range(runs):
        rng = random.Random(seed * 1000 + run_i)
        goal = room_cell(rng.choice(rooms))
        # identical obstacle stream for both behaviours
        stream = [(0.22, rng.random, rng.randint) for _ in range(1)]
        drop_seed = rng.random()
        # baseline: plan once, do not replan
        gb = [row[:] for row in GRID]
        rng_b = random.Random(seed * 1000 + run_i)
        path_b, _e = astar(gb, START, goal)
        pos = 0
        failed_b = False
        if not path_b:
            failed_b = True
        else:
            for _step in range(400):
                pos += 1
                if pos >= len(path_b):
                    break
                if rng_b.random() < 0.22:
                    ahead = path_b[min(len(path_b) - 1, pos + rng_b.randint(1, 3))]
                    if ahead not in (START, goal):
                        gb[ahead[1]][ahead[0]] = 1
                        if ahead in path_b[pos:]:
                            failed_b = True
                            break
        if failed_b:
            no_replan_fail += 1

        # with replanning
        g2 = [row[:] for row in GRID]
        rng_r = random.Random(seed * 1000 + run_i)
        path, _e = astar(g2, START, goal)
        pos = 0
        count = 0
        failed_r = False
        if not path:
            failed_r = True
        else:
            for _step in range(400):
                pos += 1
                if pos >= len(path):
                    break
                if rng_r.random() < 0.22:
                    ahead = path[min(len(path) - 1, pos + rng_r.randint(1, 3))]
                    if ahead not in (START, goal):
                        g2[ahead[1]][ahead[0]] = 1
                        count += 1
                        cur = path[max(0, pos - 1)]
                        nxt, _e2 = astar(g2, cur, goal)
                        if not nxt:
                            failed_r = True
                            break
                        path = nxt
                        pos = 0
        if failed_r:
            replan_fail += 1
        replans.append(count)

    return {
        "map": {"w": W, "h": H, "res_m": RES_M, "free_cells": sum(r.count(0) for r in GRID)},
        "trials": trials,
        "seed": seed,
        "success": trials - fails,
        "fail": fails,
        "mean_path_m": round(sum(lens) / len(lens), 1),
        "mean_straight_ratio": round(sum(ratios) / len(ratios), 3),
        "max_straight_ratio": round(max(ratios), 3),
        "mean_plan_ms": round(sum(times) / len(times), 3),
        "p95_plan_ms": round(sorted(times)[int(len(times) * 0.95)], 3),
        "mean_expanded_astar": round(sum(exps) / len(exps), 1),
        "mean_expanded_dijkstra": round(sum(dexps) / len(dexps), 1),
        "mean_dijkstra_ms": round(sum(dtimes) / len(dtimes), 3),
        "replan_runs": runs,
        "replan_mean_injections": round(sum(replans) / len(replans), 1),
        "replan_failures": replan_fail,
        "no_replan_failures": no_replan_fail,
    }


def map_payload():
    return {
        "w": W,
        "h": H,
        "res_m": RES_M,
        "grid": ["".join(str(c) for c in row) for row in GRID],
        "rooms": [{"id": r[0], "en": r[1], "ar": r[2], "cell": list(room_cell(r[0]))} for r in ROOMS],
        "start": list(START),
    }


if __name__ == "__main__":
    res = bench()
    with open("results.json", "w") as f:
        json.dump(res, f, indent=2)
    print(json.dumps(res, indent=2))
