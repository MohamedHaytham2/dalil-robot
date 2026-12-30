import json
import os
import unittest

import planner


class MapTests(unittest.TestCase):
    def test_map_shape(self):
        self.assertEqual(len(planner.GRID), planner.H)
        self.assertTrue(all(len(r) == planner.W for r in planner.GRID))

    def test_rooms_are_reachable(self):
        for rid, _en, _ar, *_rest in planner.ROOMS:
            path, _exp = planner.astar(planner.GRID, planner.START, planner.room_cell(rid))
            self.assertIsNotNone(path, rid)

    def test_paths_avoid_walls(self):
        path, _exp = planner.astar(planner.GRID, planner.START, planner.room_cell("library"))
        for x, y in path:
            self.assertEqual(planner.GRID[y][x], 0)


class PlannerTests(unittest.TestCase):
    def test_astar_matches_dijkstra_length(self):
        goal = planner.room_cell("cafe")
        a, _ = planner.astar(planner.GRID, planner.START, goal)
        d, _ = planner.dijkstra(planner.GRID, planner.START, goal)
        self.assertAlmostEqual(planner.path_len(a), planner.path_len(d), places=6)

    def test_astar_expands_fewer(self):
        goal = planner.room_cell("cafe")
        _a, ea = planner.astar(planner.GRID, planner.START, goal)
        _d, ed = planner.dijkstra(planner.GRID, planner.START, goal)
        self.assertLess(ea, ed)

    def test_blocked_goal_returns_none(self):
        grid = [row[:] for row in planner.GRID]
        gx, gy = planner.room_cell("admin")
        for dy in range(-1, 2):
            for dx in range(-1, 2):
                grid[gy + dy][gx + dx] = 1
        path, _ = planner.astar(grid, planner.START, (gx, gy))
        self.assertIsNone(path)

    def test_wall_on_path_forces_a_detour(self):
        goal = planner.room_cell("library")
        path, _ = planner.astar(planner.GRID, planner.START, goal)
        mid = path[len(path) // 2]
        grid = [row[:] for row in planner.GRID]
        grid[mid[1]][mid[0]] = 1
        new_path, _ = planner.astar(grid, planner.START, goal)
        self.assertIsNotNone(new_path)
        self.assertNotIn(mid, new_path)


class ResultsFileTests(unittest.TestCase):
    def test_results_file_matches_the_bench(self):
        path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "results.json")
        with open(path) as f:
            res = json.load(f)
        for key in ("success", "trials", "mean_plan_ms", "replan_failures", "no_replan_failures"):
            self.assertIn(key, res)
        self.assertEqual(res["success"], res["trials"])
        self.assertEqual(res["replan_failures"], 0)
        self.assertGreater(res["no_replan_failures"], 0)


if __name__ == "__main__":
    unittest.main()
