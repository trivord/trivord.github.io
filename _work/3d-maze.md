---
title: 3D Maze
order: 2
year: 2026
tags: [Retro, Raycasting, Canvas]
color: "#ff6a3d"
image: /assets/work/maze.jpg
focus: 50% 50%
summary: The classic Windows 95 screensaver, rebuilt in the browser.
play: /projects/maze/
play_label: Run the maze
code: https://github.com/trivord/trivord.github.io/blob/master/projects/maze/index.html
stack: JavaScript, Canvas 2D
images:
  - src: /assets/work/maze-2.jpg
    caption: Brick walls, tiled ceiling and carpet, drawn at low resolution for the 90s look.
---

A remake of the 3D Maze screensaver from Windows 95. A new maze is generated every run, and the camera wanders through it on its own until it finds the smiley face at the exit.

Walk over one of the spinning grey rocks and the world flips upside down, just like the original.

## How it works

- Mazes are generated with a depth-first "recursive backtracker", so there's always exactly one path between any two points.
- The 3D view is a raycaster, the same trick early shooters used: one ray per column of pixels finds the nearest wall and draws a slice of it.
- The walker keeps one hand on the wall, which is guaranteed to find the exit in this kind of maze.
- All textures are generated in code, so the whole thing is a single file with no images.
