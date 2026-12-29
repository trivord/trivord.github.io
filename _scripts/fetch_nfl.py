#!/usr/bin/env python3
"""Build the data file for the Parlay Generator page (projects/parlay/).

Downloads NFL schedules, betting lines, team stats and injury reports from
nflverse (CC BY 4.0), rates every team, and writes:

  projects/parlay/data/week.json      this week's games, lines, legs and reasons
  projects/parlay/data/record.json    every leg the model leaned to, then graded
  projects/parlay/data/backtest.json  only with --backtest (slow, run by hand)

It also calls nfl_conditions.py, which writes the data for projects/parlay/conditions.html.

Run by .github/workflows/nfl.yml. To run it yourself:
    pip install pandas numpy
    python _scripts/fetch_nfl.py
    python _scripts/fetch_nfl.py --backtest
"""

import datetime as dt
import io
import json
import math
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd

OUT = Path(__file__).resolve().parent.parent / "projects" / "parlay" / "data"
GAMES = "https://raw.githubusercontent.com/nflverse/nfldata/master/data/games.csv"
RELEASE = "https://github.com/nflverse/nflverse-data/releases/download/"

HALF_LIFE = 150      # days until a game counts half as much
RIDGE = 6            # pulls ratings toward average when there is little data
HISTORY = 800        # days of games used for ratings
SD_MARGIN = 13.0     # how far final margins and totals land from a prediction
SD_TOTAL = 13.4
LOG_LEAN = 0.05      # legs the stats like by this much go in the paper record
TEST_FROM = 2020     # backtest seasons; the settings above were chosen on 2012-2019

MOVED = {"OAK": "LV", "SD": "LAC", "STL": "LA"}
NAMES = dict(ARI="Arizona", ATL="Atlanta", BAL="Baltimore", BUF="Buffalo", CAR="Carolina", CHI="Chicago",
             CIN="Cincinnati", CLE="Cleveland", DAL="Dallas", DEN="Denver", DET="Detroit", GB="Green Bay",
             HOU="Houston", IND="Indianapolis", JAX="Jacksonville", KC="Kansas City", LA="LA Rams",
             LAC="LA Chargers", LV="Las Vegas", MIA="Miami", MIN="Minnesota", NE="New England",
             NO="New Orleans", NYG="NY Giants", NYJ="NY Jets", PHI="Philadelphia", PIT="Pittsburgh",
             SEA="Seattle", SF="San Francisco", TB="Tampa Bay", TEN="Tennessee", WAS="Washington")


# ---------- download ----------

def read_csv(url, optional=False):
    for attempt in range(4):
        try:
            with urllib.request.urlopen(url, timeout=90) as r:
                return pd.read_csv(io.BytesIO(r.read()), low_memory=False)
        except urllib.error.HTTPError as err:
            if err.code == 404 and optional:
                return None
            if attempt == 3:
                raise
        except (urllib.error.URLError, TimeoutError, ConnectionError):
            if attempt == 3:
                raise
        time.sleep(3 * (attempt + 1))


def load(first_season):
    g = read_csv(GAMES)
    g = g[g.season >= first_season].copy()
    stats = [read_csv(f"{RELEASE}stats_team/stats_team_week_{y}.csv", optional=True)
             for y in range(first_season, int(g.season.max()) + 1)]
    t = pd.concat([s for s in stats if s is not None])
    t = pd.DataFrame({"game_id": t.game_id, "team": t.team.replace(MOVED),
                      "epa": t.passing_epa.fillna(0) + t.rushing_epa.fillna(0)})
    for side in ("home", "away"):
        g[f"{side}_team"] = g[f"{side}_team"].replace(MOVED)
        g = g.merge(t.rename(columns={"team": f"{side}_team", "epa": f"{side}_epa"}),
                    on=["game_id", f"{side}_team"], how="left")
    g["day"] = pd.to_datetime(g.gameday)
    g["hfa"] = (g.location == "Home").astype(float)
    g["played"] = g.result.notna()
    return mark_new_quarterbacks(g.sort_values(["day", "game_id"]).reset_index(drop=True))


def mark_new_quarterbacks(g):
    """Flag games where a team's starter made under 60% of its last ten starts this
    season. Team ratings mostly describe the old starter, so those games are never
    suggested."""
    history, flags = {}, []
    for r in g.itertuples():
        new = []
        for team, qb in ((r.home_team, r.home_qb_id), (r.away_team, r.away_qb_id)):
            past = history.setdefault((team, r.season), [])
            last = past[-10:]
            if isinstance(qb, str):
                if len(last) >= 2 and last.count(qb) / len(last) < 0.6:
                    new.append(team)
                if r.played:
                    past.append(qb)
        flags.append(new)
    g["new_qb"] = flags
    return g


# ---------- ratings ----------

def rate(g, now):
    """Opponent-adjusted offense and defense ratings from games before `now`.
    One ridge regression on points scored, one on expected points added (EPA)."""
    tr = g[g.played & g.home_epa.notna() & g.away_epa.notna()
           & (g.day < now) & (g.day > now - pd.Timedelta(days=HISTORY))]
    teams = sorted(NAMES)
    n, k, at = len(teams), len(tr), {t: i for i, t in enumerate(teams)}
    h, a, r = tr.home_team.map(at).to_numpy(), tr.away_team.map(at).to_numpy(), np.arange(k)
    X = np.zeros((2 * k, 2 * n + 2))
    X[r, h], X[r, n + a], X[k + r, a], X[k + r, n + h] = 1, -1, 1, -1
    X[:, 2 * n] = 1
    X[r, -1], X[k + r, -1] = tr.hfa / 2, -tr.hfa / 2
    w = 0.5 ** ((now - tr.day).dt.days.to_numpy() / HALF_LIFE)
    W = np.r_[w, w]
    penalty = np.r_[np.full(2 * n, float(RIDGE)), 1e-6, 2.0]
    prior = np.zeros(2 * n + 2)
    prior[-1] = 2.0
    A = X.T @ (X * W[:, None]) + np.diag(penalty)
    fits = {}
    for key, y in (("pts", np.r_[tr.home_score, tr.away_score]),
                   ("epa", np.r_[tr.home_epa, tr.away_epa] + 22.5)):
        b = np.linalg.solve(A, X.T @ (W * y.astype(float)) + penalty * prior)
        fits[key] = dict(off=b[:n], dfn=b[n:2 * n], mu=b[2 * n], hfa=b[-1])
    return fits, at


def predict(fits, at, home, away, hfa):
    h, a, out = at[home], at[away], {}
    for key, f in fits.items():
        hs = f["mu"] + f["off"][h] - f["dfn"][a] + hfa * f["hfa"] / 2
        as_ = f["mu"] + f["off"][a] - f["dfn"][h] - hfa * f["hfa"] / 2
        out[key] = (hs - as_, hs + as_)
    return (0.75 * out["pts"][0] + 0.25 * out["epa"][0], 0.5 * out["pts"][1] + 0.5 * out["epa"][1])


# ---------- odds ----------

def dec(o):
    return 1 + o / 100 if o > 0 else 1 + 100 / -o


def above(mean, sd, line):
    """Chance a whole-number result lands above `line`, ignoring ties with it."""
    cdf = lambda x: 0.5 * (1 + math.erf((x - mean) / (sd * math.sqrt(2))))
    if float(line).is_integer():
        win, lose = 1 - cdf(line + 0.5), cdf(line - 0.5)
        return win / (win + lose)
    return 1 - cdf(line)


def fmt(x):
    s = f"{abs(x):g}"
    return "even" if x == 0 else ("+" if x > 0 else "\u2212") + s


def legs(r, margin, total):
    """All six bets on a game. `fair` is the market's chance with the bookmaker's
    cut removed; `stats` is the chance from the ratings alone."""
    H, A = NAMES[r.home_team], NAMES[r.away_team]
    out = []

    def pair(kind, line, odds, picks, p_first):
        if any(pd.isna(o) or abs(o) < 100 for o in odds):
            return
        q = [1 / dec(o) for o in odds]
        for i in (0, 1):
            out.append(dict(id=f"{r.game_id}:{kind}:{'ab'[i]}", type=kind, side="ab"[i], pick=picks[i],
                            line=None if line is None else float(line), odds=int(odds[i]),
                            fair=round(q[i] / sum(q), 4), stats=round(p_first if i == 0 else 1 - p_first, 4)))

    if pd.notna(r.spread_line):
        s = r.spread_line     # points the home team is favored by
        pair("Spread", s, (r.home_spread_odds, r.away_spread_odds), (f"{H} {fmt(-s)}", f"{A} {fmt(s)}"),
             above(margin, SD_MARGIN, s))
    pair("Moneyline", None, (r.home_moneyline, r.away_moneyline), (f"{H} to win", f"{A} to win"),
         above(margin, SD_MARGIN, 0))
    if pd.notna(r.total_line):
        pair("Total", r.total_line, (r.over_odds, r.under_odds), (f"Over {r.total_line:g}", f"Under {r.total_line:g}"),
             above(total, SD_TOTAL, r.total_line))
    return out


def grade(leg, home_score, away_score):
    """'won', 'lost' or 'push'."""
    x = home_score + away_score if leg["type"] == "Total" else home_score - away_score
    x -= leg["line"] or 0
    if x == 0:
        return "push"
    return "won" if (x > 0) == (leg["side"] == "a") else "lost"


def best_leg(options):
    options = [l for l in options if l["stats"] - l["fair"] >= LOG_LEAN]
    return max(options, key=lambda l: l["stats"] - l["fair"], default=None)


# ---------- reasons shown on each card ----------

def ordinal(n):
    return f"{n}{'th' if 10 <= n % 100 <= 20 else {1: 'st', 2: 'nd', 3: 'rd'}.get(n % 10, 'th')}"


def ranks(fits, at):
    out = {}
    for side in ("off", "dfn"):
        score = fits["pts"][side] + fits["epa"][side]
        for place, i in enumerate(np.argsort(-score), 1):
            out[(sorted(at)[i], side)] = place
    return out


def form(g, team, now, season):
    d = g[g.played & (g.season == season) & (g.day < now) & ((g.home_team == team) | (g.away_team == team))].tail(5)
    if d.empty:
        return None
    sign = np.where(d.home_team == team, 1, -1)
    m, cover = d.result * sign, (d.result - d.spread_line) * sign
    rec = lambda x: f"{int((x > 0).sum())}\u2013{int((x < 0).sum())}" + (f"\u2013{int((x == 0).sum())}" if (x == 0).any() else "")
    return dict(n=len(d), record=rec(m), ats=rec(cover), overs=int((d.total > d.total_line).sum()), margin=round(float(m.mean()), 1))


def injuries(season, week):
    d = read_csv(f"{RELEASE}injuries/injuries_{season}.csv", optional=True)
    if d is None:
        return {}, set()
    d = d[d.week == week]
    d = d.assign(team=d.team.replace(MOVED))
    order = {p: i for i, p in enumerate(["QB", "WR", "RB", "TE", "T", "OT", "G", "C", "OL", "CB", "DE", "LB", "S"])}
    out = {}
    for team, x in d[d.report_status.isin(["Out", "Doubtful"])].groupby("team"):
        x = x.assign(o=x.position.map(order).fillna(99)).sort_values("o")
        out[team] = [f"{p.full_name} ({p.position})" for p in x.itertuples()]
    return out, set(d[d.report_status.notna()].team)


# ---------- outputs ----------

def save(name, data):
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / name).write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":"), allow_nan=False) + "\n")


def kickoff(r):
    t = dt.datetime.fromisoformat(f"{r.gameday}T{r.gametime}").replace(tzinfo=ZoneInfo("America/New_York"))
    return t.astimezone(dt.timezone.utc).strftime("%Y-%m-%dT%H:%MZ")


def build_week(g):
    now = pd.Timestamp(dt.datetime.now(ZoneInfo("America/New_York")).date())
    season = int(g.season.max())
    todo = g[~g.played & (g.day >= now) & (g.season == season) & g.gametime.notna()]
    base = dict(updated=dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%MZ"), season=season, week=None, games=[])
    if len(todo):
        week = int(todo.week.min())
        d = todo[(todo.week == week) & todo.home_moneyline.notna()]
        fits, at = rate(g, now)
        rk = ranks(fits, at)
        hurt, reported = injuries(season, week)
        for r in d.itertuples():
            margin, total = predict(fits, at, r.home_team, r.away_team, r.hfa)
            side = lambda t, rest: dict(name=NAMES[t], off=ordinal(rk[(t, "off")]), dfn=ordinal(rk[(t, "dfn")]),
                                        rest=None if pd.isna(rest) else int(rest), form=form(g, t, now, season),
                                        out=hurt.get(t, []), reported=t in reported, newQb=t in r.new_qb)
            home, away = side(r.home_team, r.home_rest), side(r.away_team, r.away_rest)
            home["qb"], away["qb"] = (q if isinstance(q, str) else None for q in (r.home_qb_name, r.away_qb_name))
            base["games"].append(dict(id=r.game_id, kick=kickoff(r), neutral=r.location != "Home", home=home, away=away,
                                      margin=round(margin, 1), total=round(total, 1),
                                      skip=bool(r.new_qb), legs=legs(r, margin, total)))
        base["week"], base["kind"] = week, str(d.game_type.iloc[0]) if len(d) else "REG"
    done = g[g.played & (g.season == season)]
    base["results"] = {r.game_id: [int(r.home_score), int(r.away_score)] for r in done.itertuples()}
    return base


def beat_close(leg, r):
    """Did the line move our way after we logged it? None if it did not move."""
    if leg["type"] == "Moneyline":
        now_odds = r.home_moneyline if leg["side"] == "a" else r.away_moneyline
    else:
        now_line = r.spread_line if leg["type"] == "Spread" else r.total_line
        if pd.notna(now_line) and now_line != leg["line"]:
            return bool((now_line > leg["line"]) == (leg["side"] == "a"))
        cols = ("home_spread_odds", "away_spread_odds") if leg["type"] == "Spread" else ("over_odds", "under_odds")
        now_odds = getattr(r, cols[leg["side"] == "b"])
    if pd.isna(now_odds) or now_odds == leg["odds"]:
        return None
    return bool(dec(now_odds) < dec(leg["odds"]))


def update_record(g, week):
    path = OUT / "record.json"
    rows = json.loads(path.read_text())["legs"] if path.exists() else []
    seen = {x["game"] for x in rows}
    now = dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%MZ")
    for game in week["games"]:
        leg = None if game["skip"] or game["id"] in seen or game["kick"] <= now else best_leg(game["legs"])
        if leg:
            rows.append(dict(game=game["id"], logged=now, week=week["week"], season=week["season"],
                             match=f"{game['away']['name']} at {game['home']['name']}", result=None, beat=None,
                             **{k: leg[k] for k in ("type", "side", "pick", "line", "odds", "fair", "stats")}))
    done = {r.game_id: r for r in g[g.played].itertuples()}
    for x in rows:
        if x["result"] is None and x["game"] in done:
            r = done[x["game"]]
            x["result"], x["beat"] = grade(x, r.home_score, r.away_score), beat_close(x, r)
    save("record.json", dict(legs=rows))
    return rows


def backtest(g):
    """Replay every week since TEST_FROM using only games played before it."""
    rows = []
    d = g[(g.season >= TEST_FROM) & g.played & g.home_moneyline.notna()]
    for (season, week), wk in d.groupby(["season", "week"]):
        fits, at = rate(g, wk.day.min())
        for r in wk.itertuples():
            m, t = predict(fits, at, r.home_team, r.away_team, r.hfa)
            for l in legs(r, m, t):
                res = grade(l, r.home_score, r.away_score)
                rows.append(dict(l, season=season, week=week, game=r.game_id, skip=bool(r.new_qb), res=res,
                                 pay={"won": dec(l["odds"]), "lost": 0.0, "push": 1.0}[res]))
    x = pd.DataFrame(rows)
    x["lean"] = x.stats - x.fair
    ok = x[~x["skip"]]

    def summary(z):
        n = z[z.res != "push"]
        return dict(n=int(len(z)), won=round(float((n.res == "won").mean()), 4), expected=round(float(n.fair.mean()), 4),
                    roi=round(float(z.pay.mean() - 1), 4), se=round(float(z.pay.std() / math.sqrt(len(z))), 4))

    leans = {str(int(c * 100)): summary(ok[ok.lean >= c]) for c in (0.02, 0.05, 0.08)}
    big = summary(ok[ok.lean >= 0.12])
    types = {k: summary(ok[(ok.lean >= LOG_LEAN) & (ok.type == k)]) for k in ("Spread", "Moneyline", "Total")}
    best = ok[ok.lean >= LOG_LEAN].sort_values("lean", ascending=False).drop_duplicates("game")
    tickets = []
    for _, wk in best.groupby(["season", "week"]):
        top = wk.sort_values("lean", ascending=False).head(3)
        if len(top) == 3:
            tickets.append((top.pay.prod(), top.fair.prod()))
    pays = np.array([a for a, _ in tickets])
    parlay = dict(n=len(tickets), hit=round(float((pays > 0).mean()), 4), expected=round(float(np.mean([b for _, b in tickets])), 4),
                  roi=round(float(pays.mean() - 1), 4), se=round(float(pays.std() / math.sqrt(len(pays))), 4))
    bins, n = [], x[x.res != "push"]
    for lo in np.arange(0.1, 0.9, 0.1):
        z = n[(n.fair >= lo) & (n.fair < lo + 0.1)]
        if len(z) >= 60:
            bins.append(dict(market=round(float(z.fair.mean()), 3), won=round(float((z.res == "won").mean()), 3), n=int(len(z)),
                             stats=round(float(z.stats.mean()), 3)))
    return dict(seasons=[TEST_FROM, int(d.season.max())], through=str(d.gameday.max()), games=int(d.game_id.nunique()),
                leans=leans, types=types, big=big, parlay=parlay, calibration=bins, best=summary(best))


def main():
    if "--backtest" in sys.argv:
        g = load(TEST_FROM - 3)
        b = backtest(g)
        save("backtest.json", b)
        print(json.dumps(b, indent=1))
        return
    g = load(dt.date.today().year - 3)
    week = build_week(g)
    save("week.json", week)
    rows = update_record(g, week)
    print(f"Week {week['week']}: {len(week['games'])} games, {sum(x['skip'] for x in week['games'])} skipped for a new "
          f"quarterback, {len(rows)} legs in the record")
    try:
        import nfl_conditions
        nfl_conditions.update(g, week)
    except Exception as err:  # the parlay page should still update if this part breaks
        print(f"::warning::Game Conditions data was not updated: {type(err).__name__}: {err}")


if __name__ == "__main__":
    main()
