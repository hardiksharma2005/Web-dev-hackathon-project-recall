"""Cognee Cloud tenant client."""

from __future__ import annotations

import json
import logging
import os
from pathlib import Path
from typing import Any
from uuid import uuid4

import requests
from dotenv import load_dotenv
from pydantic import BaseModel, ConfigDict
from tenacity import (
    before_sleep_log,
    retry,
    retry_if_exception,
    stop_after_attempt,
    wait_exponential,
)

logger = logging.getLogger(__name__)

# Resolved relative to this file: src/recall/ → src/ → recall/ (repo root)
_ENV_PATH = Path(__file__).parent.parent.parent / ".env"


def _get_secret(name: str) -> str | None:
    """Resolve a config secret with two-source fallback.

    Resolution order:
    1. os.getenv(name)  — covers .env (via python-dotenv) and any host env var.
    2. st.secrets[name] — covers Streamlit Community Cloud secrets manager.
       Wrapped in a broad except so this module remains importable in
       non-Streamlit contexts (tests, scripts) without crashing.
    """
    val = os.getenv(name)
    if val:
        return val
    try:
        import streamlit as st  # noqa: PLC0415
        return st.secrets.get(name)  # type: ignore[union-attr]
    except Exception:
        return None


# ---------------------------------------------------------------------------
# Response models — extra="allow" so unknown fields never break parsing
# ---------------------------------------------------------------------------

class AddResult(BaseModel):
    model_config = ConfigDict(extra="allow")

    status: str | None = None
    pipeline_run_id: str | None = None
    dataset_id: str | None = None
    dataset_name: str | None = None
    data_ingestion_info: list[Any] | None = None


class DatasetInfo(BaseModel):
    model_config = ConfigDict(extra="allow", populate_by_name=True)

    id: str
    name: str
    created_at: str | None = None
    updated_at: str | None = None


class SearchResponse(BaseModel):
    model_config = ConfigDict(extra="allow")

    # /api/v1/search returns a list at the top level; we wrap it for consistency
    results: list[Any] = []
    raw: Any = None


class GraphDTO(BaseModel):
    model_config = ConfigDict(extra="allow")

    nodes: list[dict[str, Any]] = []
    edges: list[dict[str, Any]] = []


# ---------------------------------------------------------------------------
# Tenacity retry predicate — only retry transient errors, never 4xx
# ---------------------------------------------------------------------------

def _is_retryable(exc: BaseException) -> bool:
    if isinstance(exc, requests.HTTPError):
        return exc.response is not None and exc.response.status_code >= 500
    return isinstance(exc, (requests.ConnectionError, requests.Timeout))


# ---------------------------------------------------------------------------
# Client
# ---------------------------------------------------------------------------

class CogneeClient:
    """HTTP client for a Cognee Cloud tenant, configured from environment variables."""

    # (connect_timeout, read_timeout) in seconds
    _TIMEOUT = (10, 60)

    def __init__(self, session_id: str | None = None) -> None:
        # Load .env without overriding vars already set in the environment,
        # so test harnesses can inject values via os.environ before construction.
        # Populate os.environ from .env (no-op when .env is absent or vars already set).
        # _get_secret then reads os.environ first, falling back to st.secrets.
        load_dotenv(_ENV_PATH, override=False)

        api_key = _get_secret("COGNEE_API_KEY")
        base_url = _get_secret("COGNEE_BASE_URL")
        tenant_id = _get_secret("COGNEE_TENANT_ID")

        missing: list[str] = []
        if not api_key or api_key == "your_key_here":
            missing.append("COGNEE_API_KEY")
        if not base_url:
            missing.append("COGNEE_BASE_URL")
        if not tenant_id:
            missing.append("COGNEE_TENANT_ID")
        if missing:
            raise EnvironmentError(
                f"Missing or placeholder environment variable(s): {', '.join(missing)}. "
                "Copy .env.example to .env and fill in all three values."
            )

        self._base_url = base_url.rstrip("/")  # type: ignore[union-attr]
        self._session = requests.Session()
        self._session.headers.update(
            {
                "X-Api-Key": api_key,
                "X-Tenant-Id": tenant_id,
            }
        )
        # Default session for this client instance; auto-generated if not supplied.
        self._session_id: str = session_id or self._generate_session_id()
        # Tracks the qa entry_id and the session used for the last saved interaction,
        # so submit_feedback() can chain to it with a matching session_id.
        self._last_qa_id: str | None = None
        self._last_qa_session_id: str | None = None

    @staticmethod
    def _generate_session_id() -> str:
        """Return a short, unique session identifier prefixed with 'recall-'."""
        return f"recall-{uuid4().hex[:8]}"

    # ------------------------------------------------------------------
    # Internal request helper — retries on 5xx and network errors only
    # ------------------------------------------------------------------

    @retry(
        retry=retry_if_exception(_is_retryable),
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=1, max=10),
        before_sleep=before_sleep_log(logger, logging.WARNING),
        reraise=True,
    )
    def _request(self, method: str, path: str, **kwargs: Any) -> requests.Response:
        url = f"{self._base_url}{path}"
        kwargs.setdefault("timeout", self._TIMEOUT)
        response = self._session.request(method, url, **kwargs)
        try:
            response.raise_for_status()
        except requests.HTTPError as exc:
            body = response.text[:500]
            raise requests.HTTPError(
                f"{method} {url} → HTTP {response.status_code}: {body}",
                response=response,
            ) from exc
        return response

    def _json(self, method: str, path: str, **kwargs: Any) -> Any:
        return self._request(method, path, **kwargs).json()

    # ------------------------------------------------------------------
    # Dataset helpers
    # ------------------------------------------------------------------

    def list_datasets(self) -> list[dict[str, Any]]:
        """Return all datasets accessible to this tenant."""
        result = self._json("GET", "/api/v1/datasets/")
        # Normalise: API may return a list or {"datasets": [...]}
        if isinstance(result, list):
            return result
        return result.get("datasets", result)

    def _resolve_dataset_id(self, dataset_name: str) -> str | None:
        """Return the UUID for a dataset name, or None if not found."""
        for ds in self.list_datasets():
            if ds.get("name") == dataset_name:
                return ds.get("id")
        return None

    # ------------------------------------------------------------------
    # Data ingestion
    # ------------------------------------------------------------------

    def add_text(self, text: str, dataset_name: str) -> dict[str, Any]:
        """
        Ingest a plain-text string into a named dataset.

        POST /api/v1/add_text — JSON body with text_data (array) and datasetName.
        """
        logger.info("add_text: dataset=%s chars=%d", dataset_name, len(text))
        payload = {"text_data": [text], "datasetName": dataset_name}
        result = self._json("POST", "/api/v1/add_text", json=payload)
        return result if isinstance(result, dict) else {"raw": result}

    def add_file(self, file_path: str, dataset_name: str) -> dict[str, Any]:
        """
        Upload a file from disk into a named dataset.

        POST /api/v1/add — multipart/form-data with file part and datasetName field.
        """
        path = Path(file_path)
        if not path.exists():
            raise FileNotFoundError(f"File not found: {file_path}")
        logger.info("add_file: dataset=%s file=%s", dataset_name, path.name)
        with path.open("rb") as fh:
            files = [("data", (path.name, fh, "application/octet-stream"))]
            form = {"datasetName": dataset_name}
            result = self._json("POST", "/api/v1/add", files=files, data=form)
        return result if isinstance(result, dict) else {"raw": result}

    # ------------------------------------------------------------------
    # Knowledge graph
    # ------------------------------------------------------------------

    def cognify(self, dataset_names: list[str]) -> dict[str, Any]:
        """
        Build the knowledge graph for the given datasets.

        POST /api/v1/cognify — JSON body with datasets array.
        """
        logger.info("cognify: datasets=%s", dataset_names)
        result = self._json("POST", "/api/v1/cognify", json={"datasets": dataset_names})
        return result if isinstance(result, dict) else {"raw": result}

    def memify(self, dataset_names: list[str]) -> dict[str, Any]:
        """
        Self-improve / refine the knowledge graph.

        /api/v1/memify is not exposed on this tenant — degrades gracefully
        and returns a clear status rather than raising.
        """
        logger.warning(
            "memify: /api/v1/memify is not available on this tenant — skipping"
        )
        return {
            "status": "skipped",
            "reason": "memify endpoint not available on this tenant",
        }

    # ------------------------------------------------------------------
    # Search
    # ------------------------------------------------------------------

    @staticmethod
    def _flatten_search_results(raw: Any) -> str:
        """
        Flatten the confirmed search response shape into a single answer string.

        The API returns a list of per-dataset dicts, each containing a
        "search_result" key whose value is a list of strings:
            [{"search_result": ["str1", "str2"]}, ...]
        All strings are concatenated with double newlines.
        """
        if not isinstance(raw, list):
            return str(raw) if raw else ""
        parts: list[str] = []
        for item in raw:
            if isinstance(item, dict):
                for s in item.get("search_result", []):
                    if s:
                        parts.append(str(s))
        return "\n\n".join(parts)

    def search(
        self,
        query: str,
        search_type: str = "GRAPH_COMPLETION",
        datasets: list[str] | None = None,
        top_k: int = 10,
        save_interaction: bool = False,
        session_id: str | None = None,
    ) -> dict[str, Any]:
        """
        Run a semantic search against the knowledge graph.

        POST /api/v1/search — JSON body.
        search_type values: GRAPH_COMPLETION, RAG_COMPLETION, CHUNKS, SUMMARIES,
        TRIPLET_COMPLETION, CHUNKS_LEXICAL, NATURAL_LANGUAGE, FEELING_LUCKY, etc.

        Returns a dict with:
          "results" — raw list from the API (list of per-dataset dicts)
          "answer"  — flattened string concatenating every search_result value

        save_interaction=True persists the Q&A pair via POST /api/v1/remember/entry
        (session_id required by the API; uses the per-call value, then the client
        default, then auto-generates one) and stores the returned entry_id as
        self._last_qa_id so that submit_feedback() can chain a FeedbackEntry to it.
        Note: the Cognee REST API has no native save_interaction flag; the
        persistence is handled client-side via a second request.
        """
        used_session = session_id or self._session_id
        logger.info(
            "search: type=%s datasets=%s top_k=%d save_interaction=%s session=%s query=%r",
            search_type,
            datasets,
            top_k,
            save_interaction,
            used_session,
            query,
        )
        payload: dict[str, Any] = {
            "query": query,
            "search_type": search_type,
            "top_k": top_k,
        }
        if datasets:
            payload["datasets"] = datasets

        raw = self._json("POST", "/api/v1/search", json=payload)
        raw_list = raw if isinstance(raw, list) else []
        answer = self._flatten_search_results(raw_list)

        if save_interaction and answer:
            self._last_qa_id = self._save_qa_entry(
                query, answer, raw_list, session_id=used_session
            )

        return {"results": raw_list, "answer": answer}

    def _save_qa_entry(
        self,
        question: str,
        answer: str,
        raw: Any = None,
        session_id: str | None = None,
    ) -> str | None:
        """
        Persist a Q&A pair to POST /api/v1/remember/entry (type="qa").

        session_id is a top-level field of RememberEntryRequest alongside "entry"
        (confirmed by live 400: "session_id is required for typed memory entries").
        Returns the entry_id UUID string, or None if the call fails.
        Failures are logged as warnings rather than raised so that
        save_interaction never obscures the search result.
        """
        used_session = session_id or self._session_id
        entry: dict[str, Any] = {
            "type": "qa",
            "question": question,
            "answer": answer,
        }
        if raw is not None:
            entry["context"] = json.dumps(raw)[:2000]
        body = {"session_id": used_session, "entry": entry}
        try:
            resp = self._json("POST", "/api/v1/remember/entry", json=body)
            entry_id: str | None = resp.get("entry_id") if isinstance(resp, dict) else None
            logger.info("_save_qa_entry: session=%s entry_id=%s", used_session, entry_id)
            self._last_qa_session_id = used_session
            return entry_id
        except Exception as exc:  # noqa: BLE001
            logger.warning("_save_qa_entry: failed to persist QA entry: %s", exc)
            return None

    def submit_feedback(
        self,
        feedback_text: str,
        last_k: int = 1,
        sentiment: str | None = None,
    ) -> dict[str, Any]:
        """
        Submit feedback for the most recently saved search interaction.

        Mechanism: POST /api/v1/remember/entry with type="feedback", chaining
        to the qa_id stored by the preceding search(save_interaction=True) call.

        feedback_text — free-text description of the feedback.
        last_k        — accepted for API compatibility; not forwarded (the tenant
                        API does not expose a last_k parameter on this endpoint).
        sentiment     — "positive" → feedback_score 1, "negative" → feedback_score -1,
                        None → score omitted.

        Degrades gracefully (no raise) if no interaction has been saved yet —
        mirrors the memify() pattern.
        """
        if not self._last_qa_id or not self._last_qa_session_id:
            logger.warning(
                "submit_feedback: no saved interaction found. "
                "Call search(save_interaction=True) before submitting feedback."
            )
            return {
                "status": "unsupported",
                "reason": (
                    "No prior saved interaction. "
                    "Call search(save_interaction=True) first."
                ),
            }

        _score_map = {"positive": 1, "negative": -1}
        # FeedbackEntry: required qa_id; optional feedback_text, feedback_score.
        # session_id is top-level in RememberEntryRequest, matching the QA entry's session.
        entry: dict[str, Any] = {
            "type": "feedback",
            "qa_id": self._last_qa_id,
            "feedback_text": feedback_text,
        }
        if sentiment is not None:
            entry["feedback_score"] = _score_map.get(sentiment)

        logger.info(
            "submit_feedback: session=%s qa_id=%s sentiment=%s last_k=%d text=%r",
            self._last_qa_session_id,
            self._last_qa_id,
            sentiment,
            last_k,
            feedback_text,
        )
        body = {"session_id": self._last_qa_session_id, "entry": entry}
        result = self._json("POST", "/api/v1/remember/entry", json=body)
        return result if isinstance(result, dict) else {"raw": result}

    def record_feedback_for_answer(self, rating: str) -> dict[str, Any]:
        """
        Convenience wrapper: submit thumbs-up / thumbs-down for the last saved search.

        rating: "up"   → positive sentiment, short positive feedback_text
                "down" → negative sentiment, short negative feedback_text
        """
        if rating == "up":
            return self.submit_feedback(
                "Positive feedback: answer was helpful.",
                sentiment="positive",
            )
        if rating == "down":
            return self.submit_feedback(
                "Negative feedback: answer was not helpful.",
                sentiment="negative",
            )
        raise ValueError(f"rating must be 'up' or 'down', got {rating!r}")

    # ------------------------------------------------------------------
    # Visualisation
    # ------------------------------------------------------------------

    def visualize(
        self, dataset_names: list[str] | None = None
    ) -> dict[str, Any]:
        """
        Fetch structured graph data (nodes + edges) for one or more datasets.

        Uses GET /api/v1/datasets/{dataset_id}/graph for each named dataset.
        Resolves names to UUIDs via list_datasets. Degrades gracefully — a
        missing or erroring dataset is recorded as {"error": "..."} rather
        than raising.
        """
        if not dataset_names:
            datasets = self.list_datasets()
            dataset_names = [ds["name"] for ds in datasets]

        result: dict[str, Any] = {}
        for name in dataset_names:
            ds_id = self._resolve_dataset_id(name)
            if not ds_id:
                logger.warning("visualize: dataset %r not found, skipping", name)
                result[name] = {"error": "dataset not found"}
                continue
            try:
                graph = self._json("GET", f"/api/v1/datasets/{ds_id}/graph")
                result[name] = graph if isinstance(graph, dict) else {"raw": graph}
            except Exception as exc:  # noqa: BLE001
                logger.warning("visualize: graph endpoint failed for %r: %s", name, exc)
                result[name] = {"error": str(exc)}
        return result

    def visualize_html(self, dataset_name: str) -> str:
        """
        Fetch the self-contained D3 HTML visualization for a dataset by name.

        Uses GET /api/v1/visualize?dataset_id=<uuid> — returns a full HTML
        document (~272 KB) suitable for embedding via st.components.v1.html().
        Raises ValueError if the dataset is not found, HTTPError on API failure.
        """
        ds_id = self._resolve_dataset_id(dataset_name)
        if not ds_id:
            raise ValueError(f"Dataset {dataset_name!r} not found.")
        logger.info("visualize_html: dataset=%s id=%s", dataset_name, ds_id)
        resp = self._request("GET", "/api/v1/visualize", params={"dataset_id": ds_id})
        return resp.text

    # ------------------------------------------------------------------
    # Deletion
    # ------------------------------------------------------------------

    def delete_dataset(self, dataset_name: str) -> dict[str, Any]:
        """
        Delete a dataset and all its data by name.

        Resolves the name to a UUID via list_datasets, then calls
        DELETE /api/v1/datasets/{dataset_id}.
        """
        ds_id = self._resolve_dataset_id(dataset_name)
        if not ds_id:
            raise ValueError(
                f"Dataset {dataset_name!r} not found; cannot delete."
            )
        logger.info("delete_dataset: name=%s id=%s", dataset_name, ds_id)
        resp = self._request("DELETE", f"/api/v1/datasets/{ds_id}")
        if resp.content:
            return resp.json()
        return {"status": "deleted", "dataset_name": dataset_name}

    # ------------------------------------------------------------------
    # Convenience: full lifecycle in one call
    # ------------------------------------------------------------------

    def remember(
        self,
        text_or_path: str,
        dataset_name: str,
        improve: bool = True,
    ) -> dict[str, Any]:
        """
        Full ingest-and-index lifecycle: add → cognify → (memify if improve=True).

        text_or_path is treated as a file path if that path exists on disk;
        otherwise it is ingested as raw text. improve=True calls memify, which
        degrades gracefully if the endpoint is unavailable.
        """
        logger.info(
            "remember: dataset=%s improve=%s input_len=%d",
            dataset_name,
            improve,
            len(text_or_path),
        )

        # Stage 1 — ingest
        path = Path(text_or_path)
        if path.exists() and path.is_file():
            logger.info("remember[1/3]: add_file path=%s", path)
            add_result = self.add_file(str(path), dataset_name)
        else:
            logger.info("remember[1/3]: add_text chars=%d", len(text_or_path))
            add_result = self.add_text(text_or_path, dataset_name)
        logger.info("remember[1/3]: done → status=%s", add_result.get("status"))

        # Stage 2 — cognify
        logger.info("remember[2/3]: cognify")
        cognify_result = self.cognify([dataset_name])
        logger.info("remember[2/3]: done → status=%s", cognify_result.get("status"))

        # Stage 3 — memify (optional)
        memify_result: dict[str, Any] = {}
        if improve:
            logger.info("remember[3/3]: memify")
            memify_result = self.memify([dataset_name])
            logger.info("remember[3/3]: done → status=%s", memify_result.get("status"))

        return {
            "add": add_result,
            "cognify": cognify_result,
            "memify": memify_result,
        }
