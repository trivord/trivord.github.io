---
title: Neon Synth
order: 1
year: 2026
tags: [Audio, Synth, Canvas]
color: "#a259ff"
image: /assets/work/synth.jpg
focus: 50% 35%
summary: A playable synthesizer with a neon oscilloscope that draws every note you play.
play: /projects/synth/
play_label: Play the synth
code: https://github.com/trivord/trivord.github.io/blob/master/projects/synth/index.html
stack: JavaScript, Web Audio API, Canvas 2D
images:
  - src: /assets/work/synth-2.jpg
    caption: The Lead preset. Two slightly detuned saw waves through a resonant filter.
  - src: /assets/work/synth-3.jpg
    caption: The Bass preset, a square wave with a sine an octave below it.
---

A small synthesizer you can play in the browser, with an oscilloscope on top that draws the actual sound wave coming out of it. Switch presets or drag the wave and filter controls and you can watch the shape of the sound change as you hear it.

Play it with your computer keyboard, the mouse, or your fingers on a phone, where chords and sliding across the keys both work.

## How it works

- Every sound is generated in code with the Web Audio API. There are no recordings. Each note is a few oscillators mixed together, run through a filter, and shaped by a volume envelope (attack, decay, sustain, release).
- The six presets are just different recipes: an organ is four sine waves stacked at harmonic intervals, a pad is two saw waves slightly out of tune with each other, and a pluck is a saw wave whose filter snaps shut a split second after the note starts.
- A real oscilloscope "triggers" on the same point of the wave every sweep so the picture holds still. This one finds where the wave crosses zero going upward, and when there are several such points it picks the one that lines up best with the previous frame.
- The scope zooms to show about two and a half cycles of whatever note you just played, so a low bass note and a high lead both fill the screen.
- The glow is the same line drawn three times at different widths, and the trail comes from fading the last frame instead of erasing it, like the phosphor on an old screen.
