---
title: Stock Signals
order: 0
year: 2026
tags: [Data, Finance, Canvas]
color: "#39ff14"
image: /assets/work/stocks.jpg
focus: 50% 40%
summary: Pick a stock and see whether six classic trading strategies say buy or sell today, and how each one would have done.
play: /projects/stocks/
play_label: Check a stock
code: https://github.com/trivord/trivord.github.io/blob/master/projects/stocks/index.html
stack: JavaScript, Canvas 2D, Python, yfinance, GitHub Actions
images:
  - src: /assets/work/stocks-2.jpg
    caption: RSI on Nvidia. It bought when the stock got oversold in November, and the shaded stretch is the time it has been holding since.
  - src: /assets/work/stocks-3.jpg
    caption: The Turtle-style breakout rule on AMD over two years. Every triangle is a trade, and the orange band is the 20-day high and 10-day low it trades against.
---

Pick one of 56 stocks, ETFs or coins and six textbook trading strategies each give a verdict for today: buy, sell, or no signal. Click a strategy to see why it says what it says, the indicator it is reading on the chart, and every buy and sell it would have made.

The "If you'd followed this rule" panel replays the strategy over the chosen time range and compares it with just buying and holding. It's a quick way to see that most of these rules give up some upside in exchange for smaller drops, and that what worked for one stock often fails on the next.

## The strategies

- **Golden cross:** owns the stock while its 50-day average is above its 200-day average.
- **MACD:** owns it while the gap between the 12-day and 26-day exponential averages is above its own 9-day average.
- **RSI:** buys when the 14-day RSI drops below 30 (oversold) and sells when it rises above 70 (overbought).
- **Bollinger Bands:** buys on a close below the lower band and sells on a close above the upper band, two standard deviations around the 20-day average.
- **Breakout:** the "Turtle" rule. Buys on a close above the 20-day high and sells on a close below the 10-day low.
- **Momentum:** owns it if it is up over the past 12 months, not counting the most recent month.

## How it works

- A GitHub Action runs a small Python script after every US market close. It downloads six years of daily prices from Yahoo Finance with `yfinance` and commits one small JSON file per ticker, which republishes the site. There's no server and no API key in the page.
- Every indicator and signal is worked out in the browser from those closing prices, and checked against a pandas version of the same formulas.
- The backtest decides at each close and trades at that close, with dividends included and no fees or taxes. It's for learning how the rules behave, not financial advice.
