import os
import requests
from datetime import datetime, timezone, timedelta

API_KEY = os.environ.get("ODDS_API_KEY", "").strip()
NTFY_TOPIC = os.environ.get("NTFY_TOPIC", "vaultbox-alerts").strip()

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

now = datetime.now(timezone.utc)
cutoff = now + timedelta(hours=24)
candidates = []

S = chr(47)
ODDS_HOST = "api." + "the-odds-api.com"
NTFY_HOST = "ntfy." + "sh"

for sport in LEAGUES:
    url = f"https:{S}{S}{ODDS_HOST}{S}v4{S}sports{S}{sport}{S}odds{S}"
    params = {
        "apiKey": API_KEY,
        "regions": "us",
        "markets": "h2h",
        "oddsFormat": "american",
    }
    try:
        r = requests.get(url, params=params, timeout=15)
        if r.status_code != 200:
            continue
        for game in r.json():
            start_str = game.get("commence_time", "")
            if not start_str:
                continue
            start_dt = datetime.fromisoformat(start_str.replace("Z", "+00:00"))
            if not (now <= start_dt <= cutoff):
                continue

            away = game.get("away_team", "")
            home = game.get("home_team", "")
            prices = {}

            for book in game.get("bookmakers", []):
                for mkt in book.get("markets", []):
                    if mkt.get("key") != "h2h":
                        continue
                    for out in mkt.get("outcomes", []):
                        name = out.get("name")
                        price = out.get("price")
                        if name in (away, home) and isinstance(price, (int, float)):
                            prices.setdefault(name, []).append(price)

            for team, p_list in prices.items():
                avg_ml = round(sum(p_list) / len(p_list))
                if -240 <= avg_ml <= -120:
                    candidates.append(f"{away} @ {home} -> {team} ML ({avg_ml})")
                    break
    except Exception:
        continue

if candidates:
    body = "\n".join(candidates)
else:
    body = "0 ML candidates (-120 to -240) in the next 24h — Strict Pass ($0.00)."

requests.post(
    f"https:{S}{S}{NTFY_HOST}{S}{NTFY_TOPIC}",
    data=body.encode("utf-8"),
    headers={
        "Title": "Algorithm v2.1 Radar Alert",
        "Priority": "max",
        "Tags": "rotating_light",
    },
    timeout=15,
)
