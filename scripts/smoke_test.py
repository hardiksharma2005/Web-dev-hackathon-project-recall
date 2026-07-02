"""
Smoke test: verifies connectivity to Cognee Cloud by adding a single text entry.
Usage: python scripts/smoke_test.py
"""

import sys
import os
from pathlib import Path

# Load .env from the repo root (one level up from scripts/)
from dotenv import load_dotenv
load_dotenv(Path(__file__).parent.parent / ".env")

import requests

API_KEY = os.getenv("COGNEE_API_KEY")
BASE_URL = os.getenv("COGNEE_BASE_URL", "https://api.cognee.ai")

if not API_KEY or API_KEY == "your_key_here":
    print("ERROR: COGNEE_API_KEY is not set. Copy .env.example to .env and add your key.")
    sys.exit(1)

url = f"{BASE_URL.rstrip('/')}/api/v1/add"
headers = {
    "X-Api-Key": API_KEY,
    "Content-Type": "application/json",
}
payload = {"data": "Recall smoke test: the sky is blue."}

print(f"POST {url}")
try:
    response = requests.post(url, json=payload, headers=headers, timeout=15)
    print(f"HTTP {response.status_code}")
    print(f"Response: {response.text[:500]}")

    if response.ok:
        print("\nSUCCESS: Cognee Cloud is reachable and accepted the request.")
    else:
        print(f"\nFAILURE: Server returned {response.status_code}. Check your API key and base URL.")
        sys.exit(1)

except requests.exceptions.ConnectionError as e:
    print(f"\nFAILURE: Could not connect to {BASE_URL}. Check your network or COGNEE_BASE_URL.")
    print(f"Detail: {e}")
    sys.exit(1)
except requests.exceptions.Timeout:
    print(f"\nFAILURE: Request timed out after 15 seconds.")
    sys.exit(1)
except Exception as e:
    print(f"\nFAILURE: Unexpected error: {e}")
    sys.exit(1)
