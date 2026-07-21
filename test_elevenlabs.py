import requests
import json

api_key = "sk_f4e9156bd930b260de63114df9959fb946032fd22dc8a4c4"
url = "https://api.elevenlabs.io/v1/user/subscription"

headers = {
    "Accept": "application/json",
    "xi-api-key": api_key
}

try:
    response = requests.get(url, headers=headers)
    if response.status_code == 200:
        data = response.json()
        print("SUCCESS")
        print(f"Tier: {data.get('tier')}")
        print(f"Character Count: {data.get('character_count')} / {data.get('character_limit')}")
    else:
        print(f"FAILED: {response.status_code}")
        print(response.text)
except Exception as e:
    print(f"ERROR: {e}")
