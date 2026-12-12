---
title: Backgrounds
order: 3
selected: false   # hide from the home page's Selected work; still on /work
year: 2026
tags: [Particles, Gravity, Canvas]
color: "#00f0ff"
image: /assets/work/backgrounds.jpg
focus: 68% 50%
summary: The interactive backgrounds behind this site, from neon particles to a playable solar system.
play: /
play_label: Try them on the home page
code: https://github.com/trivord/trivord.github.io/blob/master/js/backgrounds.js
stack: JavaScript, Canvas 2D
images:
  - src: /assets/work/backgrounds-2.jpg
    caption: Particles mode. Dots link up, scatter from the cursor, and right-click sprays out more.
---

The background behind every page on this site is interactive. Switch between the two modes with the toggle in the bottom-right corner.

**Particles:** neon dots drift, link up with nearby dots, and scatter away from your cursor. Right-click empty space to spray out more.

**Gravity:** a small solar system. Click to drop an asteroid into orbit, or drag to aim and launch one. Anything that hits something bigger gets absorbed.

## How it works

- Both modes share one full-screen canvas behind the page, and your choice is remembered between visits.
- Clicks on links and buttons pass straight through, so the background never gets in the way of the page.
- It pauses in background tabs and switches to a still image for visitors who prefer reduced motion.
