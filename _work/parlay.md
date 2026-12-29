---
title: Parlay Generator
order: -1
year: 2026
tags: [Data, Sports, Modeling]
color: "#d9622b"
image: /assets/work/parlay.jpg
focus: 50% 30%
summary: Suggests NFL parlays from team stats and matchups, then shows the honest odds of each one hitting.
play: /projects/parlay/
play_label: Build a parlay
code: https://github.com/trivord/trivord.github.io/blob/master/projects/parlay/index.html
stack: JavaScript, Python, pandas, GitHub Actions
images:
  - src: /assets/work/parlay-2.jpg
    caption: The backtest. The market's odds sit on the line, and the stats model's don't.
  - src: /assets/work/parlay-3.jpg
    caption: Game Conditions, with the wind set to 18 mph and the temperature under 35°F.
---

Drag the slider toward likelier or bigger payout, press the plus to add a leg, and it builds a parlay from this week's NFL games. Every leg you add makes the chance shrink on the slip. It looks for bets where team stats and matchups disagree with the betting market, and shows the reasons behind each one. Lock the legs you like, swap the rest, and type in the price you actually see to find out whether it's a good one.

The ticket is deliberately honest. Replaying every game since 2020 showed that the stats don't beat the market, so the chance of hitting and the expected profit use the market's own odds with the bookmaker's cut removed. The page keeps a live record of its suggestions, graded every week.

A second page, [Game Conditions](/projects/parlay/conditions.html), shows what wind, cold, domes and travel usually do to the players in an upcoming game. The chart is a football field: midfield is a player's season average, and conditions gain or lose him yards from there.

## How it works

- Every team gets an offense and a defense rating from a ridge regression on points and expected points added (EPA), adjusted for opponents and weighted toward recent games.
- Those ratings give a projected margin and total for each game, which become a probability for every spread, moneyline and total.
- Games with a recent quarterback change are left out, because the ratings mostly describe the old starter.
- A parlay never uses two legs from the same game, since those results affect each other and their odds can't simply be multiplied.
- The backtest only uses what was known before each week. The model's settings were chosen on 2012 to 2019 and tested on 2020 onward.
- Game Conditions compares each player with his own season average across every game since 1999, and only counts effects that are clearly bigger than luck. A player's personal record in the wind is shown for fun but not used, because it doesn't carry over from season to season.
- A GitHub Action refreshes lines, stats and injuries during the season with free data from [nflverse](https://github.com/nflverse/nflverse-data). Forecasts come from [Open-Meteo](https://open-meteo.com/). There's no server and no API key.

It's for learning how betting odds work, not betting advice.
