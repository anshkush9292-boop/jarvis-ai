import requests
import json

url = "http://localhost:8000/speak"
payload = {"text": "Hello, this is a test"}
headers = {"Content-Type": "application/json"}

try:
    response = requests.post(url, json=payload)
    print(response.status_code)
    print(response.text)
except Exception as e:
    print(f"Error: {e}")
