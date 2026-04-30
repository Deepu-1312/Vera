import requests
import json

data = {"now": "2026-04-30T12:00:00Z", "available_triggers": ["trg_999"]}
resp = requests.post(
    "https://DeepikaChintamreddy-vera-bot.hf.space/v1/tick",
    json=data,
    headers={"Content-Type": "application/json"}
)
print(json.dumps(resp.json(), indent=2))
