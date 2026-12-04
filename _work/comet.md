---
title: Comet
order: 1
year: 2026
tags: [Game, Physics, Canvas]
color: "#ff2bd6"
image: /assets/work/comet.jpg
focus: 54% 72%
summary: A gravity game where you grow from a comet into a star, a black hole, and finally the whole universe.
play: /projects/comet/
play_label: Play Comet
code: https://github.com/trivord/trivord.github.io/blob/master/projects/comet/index.html
stack: JavaScript, Canvas 2D
images:
  - src: /assets/work/comet-2.jpg
    caption: Level 1. Aiming a launch, with the predicted path and a green target.
  - src: /assets/work/comet-3.jpg
    caption: Level 2. A star cluster orbiting a black hole.
---

You start as a tiny comet in a crowded solar system. Aim and time your launches, fly through debris to grow, and eat anything smaller than you. Anything bigger eats you.

The catch is that the planets are growing too. Thousands of debris particles orbit the sun, and every planet pulls them in, so it's a race for food. Outgrow the sun and you become a star in a bigger cluster, then a black hole among galaxies.

## How it works

- Every debris particle is simulated with real orbital mechanics, using a leapfrog integrator so orbits stay stable for minutes at a time.
- Planets and the player only pull debris inside a capture zone. Inside it, debris loses its sideways motion and spirals in, which keeps the race orderly instead of flinging debris across the map.
- While you aim, time slows down and the game simulates your path ahead, marking whether you'll hit something edible (green) or deadly (red).
- Three levels share the same rules with different scales and difficulty, linked by zoom-out transitions.
