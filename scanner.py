import os
import requests

API_KEY = os.environ["ODDS_API_KEY"].strip()
NTFY_TOPIC = os.environ["NTFY_TOPIC"].strip()

SPORTS = [
    "basketball_nba",
    "americanfootball_nfl",
    "basketball_ncaab",
    "americanfootball_ncaaf",
    "soccer_epl",
    "soccer_spain_la_liga",
    "soccer_mexico_ligamx",
    "soccer_uefa_champs_league",
]

alerts = []
base_odds = "".join(["https://api.", "the-odds-api.com", "/v4/sports/"])
base_ntfy = "".join(["https://", "ntfy.sh/"])

for sport in SPORTS:
    url = base_odds + sport + "/odds/"
    params = {
        "apiKey": API_KEY,
        "regions": "us",
        "markets": "h2h",
        "oddsFormat": "american",
    }
    res = requests.get(url, params=params, timeout=15)
    if res.status_code != 200:
        continue

    for game in res.json():
        home = game.get("home_team")
        away = game.get("away_team")
        prices = {home: [], away: []}

        for book in game.get("bookmakers", []):
            for market in book.get("markets", []):
                if market["key"] == "h2h":
                    for outcome in market["outcomes"]:
                        name = outcome["name"]
                        if name in prices:
                            prices[name].append(outcome["price"])

        for team, odds_list in prices.items():
            if len(odds_list) >= 3:
                avg_odds = round(sum(odds_list) / len(odds_list))
                if -240 <= avg_odds <= -110:
                    alerts.append(f"{away} @ {home} -> {team} ML ({avg_odds})")

body = "\n".join(alerts[:15]) if alerts else "No -110 to -240 favorites found on this scan."

requests.post(
    base_ntfy + NTFY_TOPIC,
    data=body.encode("utf-8"),
    headers={"Title": "Algorithm v2.1 Radar Alert"},
    timeout=15,
)
