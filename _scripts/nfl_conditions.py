#!/usr/bin/env python3
"""Data for the Game Conditions page (projects/parlay/conditions.html).

fetch_nfl.py calls update() on every run, which writes
  projects/parlay/data/conditions.json   upcoming games, their players and what each is used to

Once a year, before a season starts, measure the effects again:
    python _scripts/nfl_conditions.py --effects
That downloads every season since 1999 and writes
  projects/parlay/data/effects.json      what wind, cold, domes, travel and rivals do to players
  projects/parlay/data/history.json      each recent player's own record in those conditions
"""

import datetime as dt
import json
import sys
from concurrent.futures import ThreadPoolExecutor
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd

import fetch_nfl as nfl

FIRST = 1999
CALM = 8          # mph. Wind below this makes no difference
WIND_CAP = 30     # few games are windier, so stronger wind counts as this much
COLD = 35         # degrees F
DAYS_AHEAD = 8
FACTORS = ["wind", "cold", "indoor", "away", "division", "trip"]

# Which players count, the stat to follow, and how involved he must be for a game to count
ROLES = {"QB": (["QB"], "passing_yards", "attempts", 15),
         "RB": (["RB", "FB"], "rushing_yards", "carries", 8),
         "WR": (["WR", "TE"], "receiving_yards", "targets", 4)}
SHOWN = {"QB": 1, "RB": 1, "WR": 3}

# lat, lon of each team's home stadium
WHERE = dict(ARI=(33.53, -112.26), ATL=(33.76, -84.40), BAL=(39.28, -76.62), BUF=(42.77, -78.79), CAR=(35.23, -80.85),
             CHI=(41.86, -87.62), CIN=(39.10, -84.52), CLE=(41.51, -81.70), DAL=(32.75, -97.09), DEN=(39.74, -105.02),
             DET=(42.34, -83.05), GB=(44.50, -88.06), HOU=(29.68, -95.41), IND=(39.76, -86.16), JAX=(30.32, -81.64),
             KC=(39.05, -94.48), LA=(33.95, -118.34), LAC=(33.95, -118.34), LV=(36.09, -115.18), MIA=(25.96, -80.24),
             MIN=(44.97, -93.26), NE=(42.09, -71.26), NO=(29.95, -90.08), NYG=(40.81, -74.07), NYJ=(40.81, -74.07),
             PHI=(39.90, -75.17), PIT=(40.45, -80.02), SEA=(47.60, -122.33), SF=(37.40, -121.97), TB=(27.98, -82.50),
             TEN=(36.17, -86.77), WAS=(38.91, -76.86))
# Where teams played before they moved, for measuring trips
WAS_AT = dict(OAK=(37.75, -122.20), SD=(32.78, -117.12), STL=(38.63, -90.19))
RETRACTABLE = {"ARI", "ATL", "DAL", "HOU", "IND"}


def miles(a, b):
    (la1, lo1), (la2, lo2) = (np.radians((WAS_AT | WHERE)[t]) for t in (a, b))
    h = np.sin((la2 - la1) / 2) ** 2 + np.cos(la1) * np.cos(la2) * np.sin((lo2 - lo1) / 2) ** 2
    return 3959 * 2 * np.arcsin(np.sqrt(h))


def windy(mph):
    return (pd.Series(mph).clip(upper=WIND_CAP) - CALM).clip(lower=0)


def describe(g):
    """Turn each game's stadium and weather into the factors above. NaN = weather unknown."""
    g = g.copy()
    outdoors = g.roof.isin(["outdoors", "open"])
    g["indoor"] = (~outdoors).astype(float)
    g["wind"] = np.where(outdoors, windy(g.wind.to_numpy()), 0.0)
    g["cold"] = np.where(outdoors, np.where(g.temp.isna(), np.nan, g.temp < COLD), 0.0)
    g["division"] = g.div_game.astype(float)
    return g


def player_games(seasons, games):
    need = ["player_id", "player_display_name", "position", "season", "week", "game_id", "team",
            "passing_yards", "attempts", "rushing_yards", "carries", "receiving_yards", "targets"]
    url = nfl.RELEASE + "stats_player/stats_player_week_{}.csv"
    with ThreadPoolExecutor(4) as pool:
        got = [d[need] for d in pool.map(lambda y: nfl.read_csv(url.format(y), optional=True), seasons) if d is not None]
    if not got:
        return pd.DataFrame(columns=need)
    p = pd.concat(got)
    p = p.merge(games[["game_id", "gameday", "home_team", "away_team", "location", *FACTORS[:3], "division"]], on="game_id")
    p["team"] = p.team.replace(nfl.MOVED)
    p["away"] = ((p.team != p.home_team.replace(nfl.MOVED)) | (p.location != "Home")).astype(float)
    return p


# ---------- once a year ----------

def least_squares(X, y, dof):
    inv = np.linalg.inv(X.T @ X)
    b = inv @ (X.T @ y)
    r = y - X @ b
    return b, np.sqrt(np.diag(inv) * (r @ r) / (len(y) - X.shape[1] - dof))


def measure():
    g = nfl.read_csv(nfl.GAMES)
    this = int(g.season.max())
    g = describe(g[g.result.notna() & (g.season < this)])
    p = player_games(range(FIRST, this), g)
    far = {(a, h): miles(a, h) >= 1800 for a, h in set(zip(g.away_team, g.home_team))}
    p["trip"] = [float(aw and far[(a, h)]) for aw, a, h in zip(p.away, p.away_team, p.home_team)]
    known = p[p[FACTORS].notna().all(axis=1)]
    out = {"seasons": [FIRST, this - 1], "calm": CALM, "cap": WIND_CAP, "cold": COLD, "players": {}}
    for role, (positions, yards, use, least) in ROLES.items():
        d = known[known.position.isin(positions) & (known[use] >= least)]
        who = d.groupby(["player_id", "season"])
        d = d[who[yards].transform("size") >= 4]
        who = d.groupby(["player_id", "season"])
        X = (d[FACTORS] - who[FACTORS].transform("mean")).to_numpy()
        y = (d[yards] - who[yards].transform("mean")).to_numpy()
        b, se = least_squares(X, y, who.ngroups)
        # Keep only clear effects. Trips are measured so they don't blur "away", but never used.
        out["players"][role] = {f: dict(yards=round(v, 2), range=round(2 * s, 2), clear=bool(f != "trip" and abs(v) > 2 * s))
                                for f, v, s in zip(FACTORS, b, se)} | {"games": len(d)}

    t = g[(g.location == "Home") & g[["wind", "cold"]].notna().all(axis=1)]
    both = pd.concat([g[["season", f"{s}_team", "total"]].set_axis(["season", "team", "total"], axis=1) for s in ("home", "away")])
    avg = both.groupby(["season", "team"]).total.mean()
    usual = np.array([(avg[(s, h)] + avg[(s, a)]) / 2 for s, h, a in zip(t.season, t.home_team, t.away_team)])
    cols = ["wind", "cold", "indoor", "division"]
    X = np.c_[t[cols].to_numpy(), usual, np.ones(len(t))]
    b, se = least_squares(X, t.total.to_numpy(float), 0)
    out["total"] = {f: dict(points=round(v, 3), range=round(2 * s, 3), clear=bool(abs(v) > 2 * s), usual=round(float(t[f].mean()), 3))
                    for f, v, s in zip(cols, b, se)} | {"games": len(t)}
    out["outdoor_wind"] = round(float(g[g.indoor == 0].wind.mean()), 2)
    out["total_miss"] = round(float((t.total - t.total_line).abs().mean()), 1)
    nfl.save("effects.json", out)

    recent = set(p[p.season >= this - 2].player_id)
    nfl.save("history.json", {"through": this - 1, "players": own_record(p[p.player_id.isin(recent)])})
    print(json.dumps(out, indent=1))


def own_record(p):
    """[games, total yards above his season average] in windy, cold and indoor games."""
    out = {}
    for role, (positions, yards, use, _) in ROLES.items():
        d = p[p.position.isin(positions) & (p[use] >= (15 if role == "QB" else 1))]
        d = d.assign(diff=d[yards] - d.groupby(["player_id", "season"])[yards].transform("mean"))
        when = {"wind": d.wind >= 15 - CALM, "cold": d.cold == 1, "indoor": d.indoor == 1}
        for name, mask in when.items():
            for pid, x in d[mask].groupby("player_id")["diff"]:
                out.setdefault(pid, {})[name] = [int(len(x)), round(float(x.sum()), 1)]
    return out


# ---------- every run ----------

def ruled_out(season):
    d = nfl.read_csv(f"{nfl.RELEASE}injuries/injuries_{season}.csv", optional=True)
    if d is None:
        return {}, set()
    d = d.assign(team=d.team.replace(nfl.MOVED))
    x = d[d.report_status.isin(["Out", "Doubtful"])]
    return ({k: set(v) for k, v in x.groupby(["week", "team"]).gsis_id},
            set(map(tuple, d[d.report_status.notna()][["week", "team"]].drop_duplicates().to_numpy())))


def lineup(team, qb_id, qb_name, p, out, effects, past, now_rec):
    """The players to show for one team: likely starters who aren't ruled out."""
    mine = p[p.team == team]
    last = mine[["game_id", "gameday"]].drop_duplicates().sort_values("gameday").game_id.tolist()
    players, missing = [], []
    for role, (positions, yards, use, least) in ROLES.items():
        d = mine[mine.position.isin(positions) & (mine[use] > 0)]
        if role == "QB":
            order = [qb_id] if isinstance(qb_id, str) else []
        else:
            lately = d[d.game_id.isin(last[-5:])].groupby("player_id")[use].sum().sort_values(ascending=False)
            order = [i for i in lately.index if d[(d.player_id == i) & d.game_id.isin(last[-2:])].shape[0]]
        shown = 0
        for pid in order:
            if shown == SHOWN[role]:
                break
            # His whole season counts, including games for another team
            x = p[(p.player_id == pid) & (p[use] >= (least if role == "QB" else 1))]
            name = x.player_display_name.iloc[-1] if len(x) else qb_name
            if pid in out:
                missing.append(name)
                continue
            if len(x) < 4:
                if role == "QB":
                    missing.append(f"{name} (too few games this season to say)")
                continue
            wind = x.wind.fillna(effects["outdoor_wind"])
            hist = {}
            for k in ("wind", "cold", "indoor"):
                a, b = past.get(pid, {}).get(k, [0, 0]), now_rec.get(pid, {}).get(k, [0, 0])
                n = a[0] + b[0]
                hist[k] = [n, round((a[1] + b[1]) / n) if n else 0]
            players.append(dict(name=name, role=role, avg=round(float(x[yards].mean()), 1), games=len(x),
                                usual=dict(wind=round(float(wind.mean()), 2), cold=round(float(x.cold.fillna(0).mean()), 2),
                                           indoor=round(float(x.indoor.mean()), 2), away=round(float(x.away.mean()), 2),
                                           division=round(float(x.division.mean()), 2)), hist=hist))
            shown += 1
    return players, missing


def update(g, week):
    """`g` and `week` come from fetch_nfl.py, so both pages share the same ratings and lines."""
    effects = json.loads((nfl.OUT / "effects.json").read_text())
    past = json.loads((nfl.OUT / "history.json").read_text())["players"]
    today = pd.Timestamp(dt.datetime.now(ZoneInfo("America/New_York")).date())
    season = int(g.season.max())
    todo = g[~g.played & (g.season == season) & (g.day >= today) & (g.day <= today + pd.Timedelta(days=DAYS_AHEAD))
             & g.gametime.notna() & g.spread_line.notna() & g.total_line.notna()]
    out = dict(updated=dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%MZ"), games=[])
    if len(todo):
        raw = describe(g[g.played & (g.season == season)])
        p = player_games([season], raw).sort_values("gameday")
        now_rec = own_record(p)
        hurt, reported = ruled_out(season)
        fits, at = nfl.rate(g, today)
        on_slip = {x["id"] for x in week["games"] if not x["skip"] and any(l["stats"] - l["fair"] >= 0.02 for l in x["legs"])}
        for r in todo.itertuples():
            margin, total = nfl.predict(fits, at, r.home_team, r.away_team, r.hfa)
            home = r.location == "Home"
            roof = r.roof if isinstance(r.roof, str) else "retractable" if home and r.home_team in RETRACTABLE else "outdoors"
            sides = []
            for team, qid, qname in ((r.away_team, r.away_qb_id, r.away_qb_name), (r.home_team, r.home_qb_id, r.home_qb_name)):
                players, missing = lineup(team, qid, qname, p, hurt.get((r.week, team), set()), effects, past, now_rec)
                sides.append(dict(name=nfl.NAMES[team], players=players, missing=missing,
                                  reported=(r.week, team) in reported, newQb=team in r.new_qb))
            out["games"].append(dict(
                id=r.game_id, week=int(r.week), kind=r.game_type, kick=nfl.kickoff(r), place=r.stadium if isinstance(r.stadium, str) else "",
                neutral=not home, roof=roof, at=WHERE[r.home_team] if home else None, division=int(r.div_game),
                line=float(r.total_line), total=round(total, 1), margin=round(margin, 1), slip=r.game_id in on_slip,
                away=sides[0], home=sides[1]))
    nfl.save("conditions.json", out)
    print(f"Conditions: {len(out['games'])} games, {sum(len(s['players']) for x in out['games'] for s in (x['away'], x['home']))} players")


if __name__ == "__main__":
    if "--effects" in sys.argv:
        measure()
    else:
        print(__doc__)
