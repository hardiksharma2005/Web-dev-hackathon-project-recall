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

import io
import requests

API_KEY = os.getenv("COGNEE_API_KEY")
BASE_URL = os.getenv("COGNEE_BASE_URL")
TENANT_ID = os.getenv("COGNEE_TENANT_ID")

missing = []
if not API_KEY or API_KEY == "your_key_here":
    missing.append("COGNEE_API_KEY")
if not BASE_URL:
    missing.append("COGNEE_BASE_URL")
if not TENANT_ID:
    missing.append("COGNEE_TENANT_ID")
if missing:
    print(f"ERROR: Missing or unset variable(s): {', '.join(missing)}")
    print("Copy .env.example to .env and fill in all three values.")
    sys.exit(1)

url = f"{BASE_URL.rstrip('/')}/api/v1/add"
# Do not set Content-Type manually — requests sets the multipart boundary automatically
headers = {
    "X-Api-Key": API_KEY,
    "X-Tenant-Id": TENANT_ID,
}
# /api/v1/add expects multipart/form-data: 'data' is List[UploadFile], 'datasetName' is a form field
text = b"Recall smoke test: the sky is blue."
files = [("data", ("smoke_test.txt", io.BytesIO(text), "text/plain"))]
form = {"datasetName": "recall_smoke"}

print(f"POST {url}")
try:
    response = requests.post(url, files=files, data=form, headers=headers, timeout=15)
    print(f"HTTP {response.status_code}")
    print(f"Response: {response.text[:500]}")

    if response.ok:
        print("\nSUCCESS: Cognee Cloud is reachable and accepted the request.")
    elif response.status_code == 409:
        print("\nFAILURE: 409 Conflict — dataset name collision or duplicate entry. Try a different datasetName.")
        sys.exit(1)
    else:
        print(f"\nFAILURE: Server returned {response.status_code}. Check your API key, tenant ID, and base URL.")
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
