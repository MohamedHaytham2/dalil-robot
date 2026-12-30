# Dalil: a campus guide robot that replans when the way is blocked

A robot that takes a destination on a hand-drawn campus floor, plans a path with A*, drives
it, and re-plans from where it stands the moment a new wall lands in front of it. English by
default, with an العربية switch that flips the page to RTL.

This is a simulation, not ROS. The map, the planner, the driver and the replanning are real
code; there is no physical robot and no ROS 2 package here, and the page says so.

## What it does

* Pick one of twelve rooms from the console. The planner returns a path, the distance, the
  straight-line distance, the nodes it expanded and how long the plan took.
* Press Go and the robot drives the plan. Pause, reset, or change the speed while it moves.
* Switch to "drop a wall" and click the plan. If the robot is driving, it hits the new wall,
  re-plans from the cell it is standing on, and carries on. If it is stopped, the path is
  re-planned immediately.
* Counts the replans in the run, and shows the trail it has actually driven next to the plan.

## How to run

```bash
python3 app.py          # http://127.0.0.1:8096
python3 planner.py      # re-runs the benchmark and rewrites results.json
python3 -m unittest test_planner -q
```

Standard library only. No data download, no model file.

## The map

72 by 48 cells at 0.5 m per cell, hand-authored in `planner.py`: three corridors, two vertical
spines, twelve rooms with doorways, one lobby, 2,913 free cells. It is a drawing of a generic
campus floor, not a survey of a real building.

## Measured result

`planner.py` writes `results.json`. Everything below comes from that file, seed 7.

| | Value |
| --- | --- |
| Start and goal pairs | 200 |
| Reached the goal | 200 of 200 |
| Mean path length | 13.6 m |
| Mean path / straight line | 1.061 |
| Worst path / straight line | 1.082 |
| Mean plan time | 0.47 ms |
| 95th percentile plan time | 1.02 ms |
| Nodes expanded, A* | 101 |
| Nodes expanded, Dijkstra | 1,437 |
| Mean plan time, Dijkstra | 5.67 ms |

Replanning, with the same obstacle stream replayed for both behaviours, 60 runs and 8.1 walls
dropped per run:

| | Runs finished |
| --- | --- |
| Plan once, never replan | 6 of 60 |
| Replan when blocked | 60 of 60 |

## Limitations

* The map is hand-drawn and small. A* on 3,456 cells is fast because the problem is small; the
  millisecond figures say nothing about planning on a real robot's costmap.
* The robot is a point with a heading. It has no footprint, no wheel dynamics, no sensor noise
  and no local controller; it moves along the planned cells at a constant speed.
* Walls appear instantly and the robot sees them only when it reaches them. There is no map
  update from a sensor and no uncertainty.
* Diagonal moves are allowed, so paths cut corners of free space, though never through walls.
* Nothing here is ROS 2, and nothing ran on hardware.

## In plain language

What did you build? A robot page for a campus: you tell it a room, it works out the shortest
route on the floor plan, and it drives there. If something blocks the way it stops, works out a
new route from where it is, and continues.

How does it find the way? A* search on a grid, the same family of algorithm a delivery robot or
a game character uses. It scores each cell by how far it has come plus a guess of how far is
left, which is why it opens about a hundred cells where a plain breadth-first search opens
about fourteen hundred.

What happens when the way is blocked? It re-runs the search from its current cell to the same
destination, so the work it already did is thrown away but the robot does not backtrack. With
the same walls dropped, the version that never re-plans is stuck in 54 of 60 runs; this one
finishes all 60.

What would you do next? Give the robot a footprint and a local controller so it can follow the
path smoothly, let the walls come from a sensor instead of a click, and move the planner onto
ROS 2 so it can drive a real base.
