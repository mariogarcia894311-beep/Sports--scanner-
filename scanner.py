import os
import json
import requests
from datetime import datetime, timezone, timedelta

API_KEY = os.environ.get("ODDS_API_KEY", "").strip()
NTFY_TOPIC = os.environ.get("NTFY_TOPIC", "vaultbox-alerts").strip()
SNAP_FILE = "snapshot.json"

LEAGUES = [
    "basketball_nba",
    "americanfootball_nfl",
    "basketball_ncaab",
    "americanfootball_ncaaf",
    "soccer_epl",
    "soccer_spain_la_liga",
    "soccer_mexico_ligamx",
    "soccer_uefa_champs_league",
]

try:
    with open(SNAP_FILE, "r", encoding="utf-8") as f:
        old_snap = json.load(f)
except Exception:
    old_snap = {}

now = datetime.now(timezone.utc)
cutoff = now + timedelta(hours=24)
new_snap = {}
green_lights = []
traps = []
open_locks = []

S = chr(47)
ODDS_HOST = "api." + "the-odds-api.com"
NTFY_HOST = "ntfy." + "sh"

for sport in LEAGUES:
    url = f"https:{S}{S}{ODDS_HOST}{S}v4{S}sports{S}{sport}{S}odds{S}"
    params = {
        "apiKey": API_KEY,
        "regions": "us",
        "markets": "h2h,totals",
        "oddsFormat": "american",
    }
    try:
        r = requests.get(url, params=params, timeout=15)
        if r.status_code != 200:
            continue
        for game in r.json():
            gid = game.get("id", "")
            start_str = game.get("commence_time", "")
            if not gid or not start_str:
                continue
            start_dt = datetime.fromisoformat(start_str.replace("Z", "+00:00"))
            if not (now <= start_dt <= cutoff):
                continue

            away = game.get("away_team", "")
            home = game.get("home_team", "")
            prices = {}
            totals = []

            for book in game.get("bookmakers", []):
                for mkt in book.get("markets", []):
                    if mkt.get("key") == "h2h":
                        for out in mkt.get("outcomes", []):
                            name = out.get("name")
                            price = out.get("price")
                            if name in (away, home) and isinstance(price, (int, float)):
                                prices.setdefault(name, []).append(price)
                    elif mkt.get("key") == "totals":
                        for out in mkt.get("outcomes", []):
                            pt = out.get("point")
                            if isinstance(pt, (int, float)):
                                totals.append(pt)

            avg_total = round(sum(totals) / len(totals), 1) if totals else None
            prev_entry = old_snap.get(gid, {})

            if avg_total is not None:
                open_total = prev_entry.get("open_total", avg_total)
                if open_total - avg_total >= 3.0:
                    traps.append(f"TRAP WARNING (Total Drop): {away} @ {home} O/U {open_total} -> {avg_total}")
            else:
                open_total = prev_entry.get("open_total")

            for team, p_list in prices.items():
                avg_ml = round(sum(p_list) / len(p_list))
                if -240 <= avg_ml <= -120:
                    if prev_entry.get("team") == team:
                        open_ml = prev_entry.get("open_ml", avg_ml)
                    else:
                        open_ml = avg_ml

                    new_snap[gid] = {
                        "matchup": f"{away} @ {home}",
                        "team": team,
                        "open_ml": open_ml,
                        "last_ml": avg_ml,
                        "open_total": open_total,
                        "last_total": avg_total,
                        "start": start_str,
                    }

                    diff = open_ml - avg_ml
                    if diff >= 10:
                        green_lights.append(f"GREEN LIGHT STEAM: {team} ML ({open_ml} -> {avg_ml}) [+{diff}c]")
                    elif diff <= -10:
                        traps.append(f"TRAP WARNING (Drift): {team} ML ({open_ml} -> {avg_ml}) [{diff}c]")
                    else:
                        open_locks.append(f"WATCH: {away} @ {home} -> {team} ML ({open_ml} -> {avg_ml})")
                    break
    except Exception:
        continue

with open(SNAP_FILE, "w", encoding="utf-8") as f:
    json.dump(new_snap, f, indent=2)

lines = []
if green_lights:
    lines.extend(green_lights)
if traps:
    lines.extend(traps)
if open_locks:
    lines.extend(open_locks)

body = "\n".join(lines) if lines else "0 ML candidates (-120 to -240) in next 24h — Strict Pass ($0.00)."

requests.post(
    f"https:{S}{S}{NTFY_HOST}{S}{NTFY_TOPIC}",
    data=body.encode("utf-8"),
    headers={
        "Title": "Algorithm v2.1 Steam & Trap Radar",
        "Priority": "max",
        "Tags": "rotating_light",
    },
    timeout=15,
)
