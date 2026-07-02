# Recall

A second-brain app backed by the [Cognee Cloud](https://cognee.ai) memory API.

## Setup (Windows)

```bat
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
copy .env.example .env
```

Open `.env` and replace `your_key_here` with your Cognee API key, then run the smoke test:

```bat
python scripts/smoke_test.py
```

A `SUCCESS` message confirms your key is valid and Cognee Cloud is reachable.
