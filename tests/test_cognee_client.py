"""Unit tests for CogneeClient — no network calls; all requests are mocked."""

from __future__ import annotations

import os
from unittest.mock import MagicMock, call, patch

import pytest
import requests

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

_GOOD_ENV = {
    "COGNEE_API_KEY": "test-key-abc",
    "COGNEE_BASE_URL": "https://test.cognee.example.com",
    "COGNEE_TENANT_ID": "tenant-123",
}


def _make_response(status_code: int, json_data=None, text: str = "") -> MagicMock:
    """Build a mock requests.Response."""
    mock = MagicMock()
    mock.status_code = status_code
    mock.text = text or (str(json_data) if json_data else "")
    mock.content = b"x"  # non-empty so delete_dataset calls .json()
    if status_code >= 400:
        err = requests.HTTPError(
            f"HTTP {status_code}", response=mock
        )
        mock.raise_for_status.side_effect = err
    else:
        mock.raise_for_status.return_value = None
        mock.json.return_value = json_data if json_data is not None else {}
    return mock


def _make_client(env: dict | None = None):
    """Construct a CogneeClient with env vars injected and dotenv disabled."""
    merged = {**_GOOD_ENV, **(env or {})}
    with patch.dict(os.environ, merged, clear=False), \
         patch("recall.cognee_client.load_dotenv"):
        from recall.cognee_client import CogneeClient
        return CogneeClient()


# ---------------------------------------------------------------------------
# Environment validation
# ---------------------------------------------------------------------------

class TestEnvValidation:
    def test_missing_api_key_raises(self):
        env = {**_GOOD_ENV, "COGNEE_API_KEY": ""}
        with patch.dict(os.environ, env, clear=False), \
             patch("recall.cognee_client.load_dotenv"):
            from recall.cognee_client import CogneeClient
            with pytest.raises(EnvironmentError, match="COGNEE_API_KEY"):
                CogneeClient()

    def test_placeholder_api_key_raises(self):
        env = {**_GOOD_ENV, "COGNEE_API_KEY": "your_key_here"}
        with patch.dict(os.environ, env, clear=False), \
             patch("recall.cognee_client.load_dotenv"):
            from recall.cognee_client import CogneeClient
            with pytest.raises(EnvironmentError, match="COGNEE_API_KEY"):
                CogneeClient()

    def test_missing_base_url_raises(self):
        env = {k: v for k, v in _GOOD_ENV.items() if k != "COGNEE_BASE_URL"}
        with patch.dict(os.environ, env, clear=False), \
             patch("recall.cognee_client.load_dotenv"):
            # Ensure the var is actually absent
            os.environ.pop("COGNEE_BASE_URL", None)
            from recall.cognee_client import CogneeClient
            with pytest.raises(EnvironmentError, match="COGNEE_BASE_URL"):
                CogneeClient()

    def test_missing_tenant_id_raises(self):
        env = {k: v for k, v in _GOOD_ENV.items() if k != "COGNEE_TENANT_ID"}
        with patch.dict(os.environ, env, clear=False), \
             patch("recall.cognee_client.load_dotenv"):
            os.environ.pop("COGNEE_TENANT_ID", None)
            from recall.cognee_client import CogneeClient
            with pytest.raises(EnvironmentError, match="COGNEE_TENANT_ID"):
                CogneeClient()

    def test_multiple_missing_vars_listed_in_error(self):
        with patch.dict(os.environ, {"COGNEE_API_KEY": "your_key_here"}, clear=False), \
             patch("recall.cognee_client.load_dotenv"):
            os.environ.pop("COGNEE_BASE_URL", None)
            os.environ.pop("COGNEE_TENANT_ID", None)
            from recall.cognee_client import CogneeClient
            with pytest.raises(EnvironmentError) as exc_info:
                CogneeClient()
            msg = str(exc_info.value)
            assert "COGNEE_API_KEY" in msg
            assert "COGNEE_BASE_URL" in msg
            assert "COGNEE_TENANT_ID" in msg


# ---------------------------------------------------------------------------
# Request construction — headers, path, body
# ---------------------------------------------------------------------------

class TestHeaders:
    def test_both_auth_headers_are_sent(self):
        client = _make_client()
        assert client._session.headers["X-Api-Key"] == "test-key-abc"
        assert client._session.headers["X-Tenant-Id"] == "tenant-123"


class TestAddText:
    def test_posts_to_add_text_endpoint(self):
        client = _make_client()
        client._session.request = MagicMock(
            return_value=_make_response(200, {"status": "ok"})
        )
        client.add_text("Hello world", "my_dataset")

        args, kwargs = client._session.request.call_args
        assert args[0] == "POST"
        assert args[1].endswith("/api/v1/add_text")

    def test_body_contains_text_data_array_and_dataset_name(self):
        client = _make_client()
        client._session.request = MagicMock(
            return_value=_make_response(200, {"status": "ok"})
        )
        client.add_text("The sky is blue.", "recall_smoke")

        _, kwargs = client._session.request.call_args
        body = kwargs["json"]
        assert body["text_data"] == ["The sky is blue."]
        assert body["datasetName"] == "recall_smoke"

    def test_returns_parsed_dict(self):
        client = _make_client()
        client._session.request = MagicMock(
            return_value=_make_response(200, {"status": "PipelineRunCompleted"})
        )
        result = client.add_text("hi", "ds")
        assert result["status"] == "PipelineRunCompleted"


class TestAddFile:
    def test_posts_multipart_to_add_endpoint(self, tmp_path):
        f = tmp_path / "doc.txt"
        f.write_text("content")

        client = _make_client()
        client._session.request = MagicMock(
            return_value=_make_response(200, {"status": "ok"})
        )
        client.add_file(str(f), "file_dataset")

        args, kwargs = client._session.request.call_args
        assert args[0] == "POST"
        assert args[1].endswith("/api/v1/add")
        assert kwargs["data"]["datasetName"] == "file_dataset"
        # files kwarg must be present and contain the "data" part
        assert any(part[0] == "data" for part in kwargs["files"])

    def test_missing_file_raises_before_request(self):
        client = _make_client()
        client._session.request = MagicMock()
        with pytest.raises(FileNotFoundError):
            client.add_file("/nonexistent/path/file.txt", "ds")
        client._session.request.assert_not_called()


class TestSearch:
    def test_posts_to_search_endpoint(self):
        client = _make_client()
        client._session.request = MagicMock(
            return_value=_make_response(200, [])
        )
        client.search("What is AI?")

        args, _ = client._session.request.call_args
        assert args[0] == "POST"
        assert args[1].endswith("/api/v1/search")

    def test_body_has_query_type_and_top_k(self):
        client = _make_client()
        client._session.request = MagicMock(
            return_value=_make_response(200, [])
        )
        client.search("test query", search_type="RAG_COMPLETION", top_k=5)

        _, kwargs = client._session.request.call_args
        body = kwargs["json"]
        assert body["query"] == "test query"
        assert body["search_type"] == "RAG_COMPLETION"
        assert body["top_k"] == 5

    def test_datasets_included_when_provided(self):
        client = _make_client()
        client._session.request = MagicMock(
            return_value=_make_response(200, [])
        )
        client.search("q", datasets=["ds_a", "ds_b"])

        _, kwargs = client._session.request.call_args
        assert kwargs["json"]["datasets"] == ["ds_a", "ds_b"]

    def test_datasets_omitted_when_none(self):
        client = _make_client()
        client._session.request = MagicMock(
            return_value=_make_response(200, [])
        )
        client.search("q")

        _, kwargs = client._session.request.call_args
        assert "datasets" not in kwargs["json"]

    def test_search_result_lists_are_flattened_into_answer_string(self):
        raw = [
            {"search_result": ["Marie Curie discovered radium.", "She won two Nobels."]},
            {"search_result": ["She also discovered polonium."]},
        ]
        client = _make_client()
        client._session.request = MagicMock(return_value=_make_response(200, raw))
        result = client.search("q")
        assert result["answer"] == (
            "Marie Curie discovered radium.\n\n"
            "She won two Nobels.\n\n"
            "She also discovered polonium."
        )
        assert result["results"] == raw

    def test_empty_search_result_gives_empty_answer(self):
        client = _make_client()
        client._session.request = MagicMock(return_value=_make_response(200, []))
        result = client.search("q")
        assert result["answer"] == ""
        assert result["results"] == []

    def test_datasets_omitted_when_none(self):
        client = _make_client()
        client._session.request = MagicMock(return_value=_make_response(200, []))
        client.search("q")
        _, kwargs = client._session.request.call_args
        assert "datasets" not in kwargs["json"]

    def test_save_interaction_true_posts_qa_entry(self):
        raw = [{"search_result": ["The answer."]}]
        # Two calls: search → remember/entry
        search_resp = _make_response(200, raw)
        qa_resp = _make_response(200, {"entry_type": "qa", "entry_id": "uuid-123"})
        client = _make_client()
        client._session_id = "fixed-session-42"
        client._session.request = MagicMock(side_effect=[search_resp, qa_resp])

        result = client.search("q", save_interaction=True)

        assert client._session.request.call_count == 2
        second_args, second_kwargs = client._session.request.call_args_list[1]
        assert second_args[0] == "POST"
        assert second_args[1].endswith("/api/v1/remember/entry")
        body = second_kwargs["json"]
        # session_id is top-level in RememberEntryRequest
        assert body["session_id"] == "fixed-session-42"
        # discriminated union is nested under "entry"
        entry = body["entry"]
        assert entry["type"] == "qa"
        assert entry["question"] == "q"
        assert "The answer." in entry["answer"]
        # qa_id and session stashed for feedback chaining
        assert client._last_qa_id == "uuid-123"
        assert client._last_qa_session_id == "fixed-session-42"
        assert result["answer"] == "The answer."

    def test_save_interaction_per_call_session_overrides_client_default(self):
        raw = [{"search_result": ["ans"]}]
        client = _make_client()
        client._session_id = "default-session"
        client._session.request = MagicMock(
            side_effect=[
                _make_response(200, raw),
                _make_response(200, {"entry_type": "qa", "entry_id": "eid"}),
            ]
        )
        client.search("q", save_interaction=True, session_id="override-session")

        _, second_kwargs = client._session.request.call_args_list[1]
        assert second_kwargs["json"]["session_id"] == "override-session"
        assert client._last_qa_session_id == "override-session"

    def test_save_interaction_false_does_not_post_qa_entry(self):
        client = _make_client()
        client._session.request = MagicMock(return_value=_make_response(200, []))
        client.search("q", save_interaction=False)
        assert client._session.request.call_count == 1
        assert client._last_qa_id is None
        assert client._last_qa_session_id is None


class TestCognify:
    def test_posts_json_with_datasets_array(self):
        client = _make_client()
        client._session.request = MagicMock(
            return_value=_make_response(200, {"status": "ok"})
        )
        client.cognify(["ds1", "ds2"])

        _, kwargs = client._session.request.call_args
        assert kwargs["json"]["datasets"] == ["ds1", "ds2"]


class TestMemify:
    def test_degrades_gracefully_without_network_call(self):
        client = _make_client()
        client._session.request = MagicMock()
        result = client.memify(["ds"])
        assert result["status"] == "skipped"
        client._session.request.assert_not_called()


# ---------------------------------------------------------------------------
# Retry behaviour
# ---------------------------------------------------------------------------

class TestSessionId:
    def test_session_id_auto_generated_when_not_provided(self):
        client = _make_client()
        assert client._session_id.startswith("recall-")
        assert len(client._session_id) > len("recall-")

    def test_session_id_accepted_at_construction(self):
        with patch.dict(os.environ, _GOOD_ENV, clear=False), \
             patch("recall.cognee_client.load_dotenv"):
            from recall.cognee_client import CogneeClient
            client = CogneeClient(session_id="my-fixed-session")
        assert client._session_id == "my-fixed-session"

    def test_two_clients_get_different_auto_sessions(self):
        c1 = _make_client()
        c2 = _make_client()
        assert c1._session_id != c2._session_id


class TestFeedback:
    def _feedback_client(self, qa_id: str = "qa-uuid-999", session: str = "sess-abc"):
        """Helper: client already primed with a saved interaction."""
        client = _make_client()
        client._last_qa_id = qa_id
        client._last_qa_session_id = session
        return client

    def test_submit_feedback_posts_to_remember_entry(self):
        client = self._feedback_client()
        client._session.request = MagicMock(
            return_value=_make_response(
                200, {"entry_type": "feedback", "entry_id": "fb-uuid-1"}
            )
        )
        result = client.submit_feedback("Very helpful!", sentiment="positive")

        args, kwargs = client._session.request.call_args
        assert args[0] == "POST"
        assert args[1].endswith("/api/v1/remember/entry")
        body = kwargs["json"]
        # session_id is top-level in RememberEntryRequest
        assert body["session_id"] == "sess-abc"
        # FeedbackEntry is nested under "entry"
        entry = body["entry"]
        assert entry["type"] == "feedback"
        assert entry["qa_id"] == "qa-uuid-999"
        assert entry["feedback_text"] == "Very helpful!"
        assert entry["feedback_score"] == 1
        assert result["entry_type"] == "feedback"

    def test_qa_and_feedback_share_same_session_id(self):
        raw = [{"search_result": ["The answer."]}]
        client = _make_client()
        client._session_id = "shared-session-99"
        client._session.request = MagicMock(
            side_effect=[
                _make_response(200, raw),
                _make_response(200, {"entry_type": "qa", "entry_id": "qa-eid"}),
                _make_response(200, {"entry_type": "feedback", "entry_id": "fb-eid"}),
            ]
        )
        client.search("q", save_interaction=True)
        client.submit_feedback("great!", sentiment="positive")

        qa_body = client._session.request.call_args_list[1][1]["json"]
        fb_body = client._session.request.call_args_list[2][1]["json"]
        assert qa_body["session_id"] == fb_body["session_id"] == "shared-session-99"

    def test_submit_feedback_negative_sentiment_sends_minus_one(self):
        client = self._feedback_client()
        client._session.request = MagicMock(
            return_value=_make_response(200, {"entry_type": "feedback", "entry_id": "x"})
        )
        client.submit_feedback("Not helpful.", sentiment="negative")

        _, kwargs = client._session.request.call_args
        assert kwargs["json"]["entry"]["feedback_score"] == -1

    def test_submit_feedback_no_sentiment_omits_score(self):
        client = self._feedback_client()
        client._session.request = MagicMock(
            return_value=_make_response(200, {"entry_type": "feedback", "entry_id": "x"})
        )
        client.submit_feedback("Neutral comment.")

        _, kwargs = client._session.request.call_args
        assert "feedback_score" not in kwargs["json"]["entry"]

    def test_submit_feedback_degrades_when_no_saved_interaction(self):
        client = _make_client()
        assert client._last_qa_id is None
        assert client._last_qa_session_id is None
        client._session.request = MagicMock()

        result = client.submit_feedback("good answer")

        assert result["status"] == "unsupported"
        client._session.request.assert_not_called()

    def test_record_feedback_for_answer_up_maps_to_positive(self):
        client = self._feedback_client(session="sess-up")
        client._session.request = MagicMock(
            return_value=_make_response(200, {"entry_type": "feedback", "entry_id": "x"})
        )
        client.record_feedback_for_answer("up")

        _, kwargs = client._session.request.call_args
        entry = kwargs["json"]["entry"]
        assert entry["feedback_score"] == 1
        assert "helpful" in entry["feedback_text"].lower()

    def test_record_feedback_for_answer_down_maps_to_negative(self):
        client = self._feedback_client(session="sess-down")
        client._session.request = MagicMock(
            return_value=_make_response(200, {"entry_type": "feedback", "entry_id": "x"})
        )
        client.record_feedback_for_answer("down")

        _, kwargs = client._session.request.call_args
        assert kwargs["json"]["entry"]["feedback_score"] == -1

    def test_record_feedback_invalid_rating_raises(self):
        client = _make_client()
        with pytest.raises(ValueError, match="'up' or 'down'"):
            client.record_feedback_for_answer("meh")


class TestRetry:
    def test_5xx_triggers_retry_up_to_three_times(self, monkeypatch):
        # Suppress tenacity's sleep so the test doesn't actually wait
        monkeypatch.setattr("time.sleep", lambda *_: None)

        client = _make_client()
        resp_500 = _make_response(500, text="Server Error")
        resp_200 = _make_response(200, {"status": "ok"})

        client._session.request = MagicMock(
            side_effect=[resp_500, resp_500, resp_200]
        )
        result = client._json("GET", "/api/v1/test")
        assert client._session.request.call_count == 3
        assert result["status"] == "ok"

    def test_5xx_exhausted_retries_raises(self, monkeypatch):
        monkeypatch.setattr("time.sleep", lambda *_: None)

        client = _make_client()
        resp_500 = _make_response(500, text="Server Error")
        client._session.request = MagicMock(side_effect=[resp_500, resp_500, resp_500])

        with pytest.raises(requests.HTTPError):
            client._json("GET", "/api/v1/test")
        assert client._session.request.call_count == 3

    def test_4xx_does_not_retry(self, monkeypatch):
        monkeypatch.setattr("time.sleep", lambda *_: None)

        client = _make_client()
        resp_400 = _make_response(400, text="Bad Request")
        client._session.request = MagicMock(side_effect=[resp_400])

        with pytest.raises(requests.HTTPError):
            client._json("POST", "/api/v1/test")
        # Must not retry — exactly one attempt
        assert client._session.request.call_count == 1

    def test_connection_error_triggers_retry(self, monkeypatch):
        monkeypatch.setattr("time.sleep", lambda *_: None)

        client = _make_client()
        resp_200 = _make_response(200, {"ok": True})
        client._session.request = MagicMock(
            side_effect=[requests.ConnectionError("refused"), resp_200]
        )
        result = client._json("GET", "/api/v1/health")
        assert client._session.request.call_count == 2
        assert result["ok"] is True
