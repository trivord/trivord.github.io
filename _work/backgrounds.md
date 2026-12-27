---
title: Backgrounds
order: 4
selected: false   # hide from the home page's Selected work; still on /work
year: 2026
tags: [Particles, Gravity, Canvas]
color: "#00f0ff"
image: /assets/work/backgrounds.jpg
focus: 68% 50%
summary: The interactive backgrounds behind this site, from a flowing particle stream to a playable solar system.
play: /
play_label: Try them on the home page
code: https://github.com/trivord/trivord.github.io/blob/master/js/backgrounds.js
stack: JavaScript, Canvas 2D
images:
  - src: /assets/work/backgrounds-2.jpg
    caption: Particles mode. A stream of fine cyan dust, parting around the cursor.
---

The background behind every page on this site is interactive. Switch between the two modes with the BG switch in the header.

**Particles:** thousands of fine cyan specks flow across the page along a drifting wave, with a few glowing ribbons riding it. Hover to part the stream. Click and hold to blast new dust out of your cursor, harder the longer you hold, then let go to send out a shockwave. The blasted dust stays, slowly drifts back, and joins the stream.

**Gravity:** a small solar system. Click to drop an asteroid into orbit, or drag to aim and launch one. Anything that hits something bigger gets absorbed.

## How it works

- Both modes share one full-screen canvas behind the page, and your choice is remembered between visits.
- Each speck follows the river's moving centre line, gets pushed away near the cursor, then eases back into its lane. Specks are drawn in one pass per colour with additive blending, which keeps it smooth at 60 frames per second.
- Clicks on links and buttons pass straight through, so the background never gets in the way of the page.
- The animation runs in fixed steps of 1/60 of a second, so it moves at the same speed on 60 Hz and 120 Hz screens, and it keeps fewer blasted particles if a device starts to struggle.
- It pauses in background tabs and switches to a still image for visitors who prefer reduced motion.
