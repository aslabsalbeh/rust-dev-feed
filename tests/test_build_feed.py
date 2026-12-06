from datetime import datetime, timezone
import scripts.build_feed as build_feed


class FakeResponse:
    def __init__(self, payload):
        self.payload = payload
    def raise_for_status(self):
        return None
    def json(self):
        return self.payload


def test_malformed_record_fails_closed(monkeypatch):
    monkeypatch.setattr(build_feed.requests, "get", lambda *args, **kwargs:
                        FakeResponse({"total": 1, "skip": 0, "take": 50,
                                      "results": [{"message": "missing id"}]}))
    try:
        build_feed.fetch_source("Rust", datetime(2026, 9, 1, tzinfo=timezone.utc))
    except RuntimeError as error:
        assert "invalid ID/date" in str(error)
    else:
        raise AssertionError("Malformed source records must not cause a partial archive.")


def test_is_noise_keeps_multiline_merge_with_real_content():
    assert build_feed.is_noise("Merge from main") is True
    assert build_feed.is_noise(
        "Merge from main\nFixed sprinkler not watering"
    ) is False


def test_load_existing_corruption_fails_loudly(tmp_path, monkeypatch):
    path = tmp_path / "commits.json"
    path.write_text("{broken", encoding="utf-8")
    monkeypatch.setattr(build_feed, "OUTPUT_FILE", path)
    try:
        build_feed.load_existing()
    except RuntimeError:
        pass
    else:
        raise AssertionError("Corrupt existing state must fail loudly.")


def test_offset_timestamp_is_converted_not_relabelled():
    parsed = build_feed.parse_utc_timestamp("2026-09-02T20:00:00-04:00")
    assert parsed == datetime(2026, 9, 3, 0, 0, tzinfo=timezone.utc)


class StatusResponse(FakeResponse):
    def __init__(self, payload, status_code=200, headers=None):
        super().__init__(payload)
        self.status_code = status_code
        self.headers = headers or {}


def test_fetch_json_retries_transient_status(monkeypatch):
    responses = iter([
        StatusResponse({}, status_code=503),
        StatusResponse({"results": [], "total": 0, "skip": 0, "take": 50}),
    ])
    sleeps = []
    monkeypatch.setattr(build_feed.requests, "get", lambda *args, **kwargs: next(responses))
    monkeypatch.setattr(build_feed.time, "sleep", sleeps.append)

    payload = build_feed.fetch_json("https://example.test", {"p": 1}, "Rust")

    assert payload["total"] == 0
    assert sleeps == [build_feed.FETCH_RETRY_BACKOFF_SECONDS]


def test_fetch_json_retries_network_error_then_succeeds(monkeypatch):
    calls = []

    def get(*args, **kwargs):
        calls.append(True)
        if len(calls) == 1:
            raise build_feed.requests.ConnectionError("temporary")
        return StatusResponse({"results": [], "total": 0, "skip": 0, "take": 50})

    sleeps = []
    monkeypatch.setattr(build_feed.requests, "get", get)
    monkeypatch.setattr(build_feed.time, "sleep", sleeps.append)

    payload = build_feed.fetch_json("https://example.test", {"p": 1}, "Rust")

    assert payload["total"] == 0
    assert len(calls) == 2
    assert len(sleeps) == 1


def test_fetch_json_gives_up_after_bounded_retries(monkeypatch):
    monkeypatch.setattr(
        build_feed.requests,
        "get",
        lambda *args, **kwargs: StatusResponse({}, status_code=503),
    )
    sleeps = []
    monkeypatch.setattr(build_feed.time, "sleep", sleeps.append)

    try:
        build_feed.fetch_json("https://example.test", {"p": 1}, "Rust")
    except RuntimeError as error:
        assert "after 3 attempts" in str(error)
    else:
        raise AssertionError("Persistent failures must not loop forever.")

    assert len(sleeps) == build_feed.FETCH_RETRIES


def test_commit_message_length_is_bounded_on_ingest():
    commit, _ = build_feed.parse_record(
        {
            "id": 1,
            "created": "2026-09-02T20:00:00",
            "repo": "Rust",
            "message": "x" * (build_feed.MAX_COMMIT_MESSAGE_CHARS + 100),
        },
        "Rust",
    )

    assert len(commit["message"]) <= build_feed.MAX_COMMIT_MESSAGE_CHARS + len(" [truncated]")
    assert commit["message"].endswith("[truncated]")


def _commit(commit_id, created):
    return {
        "id": commit_id,
        "created": created,
        "message": f"Relevant change {commit_id}",
        "repo": "Rust",
        "user": {"name": "Tester"},
    }


def test_page_total_change_restarts_and_returns_a_stable_pass(monkeypatch):
    """A new commit during pagination must trigger a clean restart, not a gap."""
    pass_one = [
        {"total": 2, "skip": 0, "take": 1,
         "results": [_commit(2, "2026-09-02T00:00:00Z")]},
        {"total": 3, "skip": 1, "take": 1, "results": []},
    ]
    pass_two = [
        {"total": 2, "skip": 0, "take": 1,
         "results": [_commit(2, "2026-09-02T00:00:00Z")]},
        {"total": 2, "skip": 1, "take": 1,
         "results": [_commit(1, "2026-09-01T12:00:00Z")]},
        # The final consistency probe re-reads page 1.
        {"total": 2, "skip": 0, "take": 1,
         "results": [_commit(2, "2026-09-02T00:00:00Z")]},
    ]
    pages = iter(pass_one + pass_two)

    calls = []

    def get(*args, **kwargs):
        calls.append(kwargs.get("params"))
        return FakeResponse(next(pages))

    monkeypatch.setattr(build_feed.requests, "get", get)

    commits = build_feed.fetch_source(
        "Rust",
        datetime(2026, 9, 1, tzinfo=timezone.utc),
    )

    assert [commit["id"] for commit in commits] == [2, 1]
    assert calls.count({"p": 1}) == 3
    assert calls.count({"p": 2}) == 2


def test_persistent_page_total_change_fails_closed(monkeypatch):
    """Repeated shifts must preserve the archive rather than return a gap."""
    calls = []

    def get(*args, **kwargs):
        page = kwargs.get("params", {}).get("p")
        calls.append(page)
        if page == 1:
            return FakeResponse({
                "total": 2, "skip": 0, "take": 1,
                "results": [_commit(2, "2026-09-02T00:00:00Z")],
            })
        return FakeResponse({"total": 3, "skip": 1, "take": 1, "results": []})

    monkeypatch.setattr(build_feed.requests, "get", get)

    try:
        build_feed.fetch_source(
            "Rust",
            datetime(2026, 9, 1, tzinfo=timezone.utc),
        )
    except RuntimeError as error:
        assert "after 3 attempts" in str(error)
    else:
        raise AssertionError("Persistent pagination changes must fail closed.")

    assert calls.count(1) == 3
    assert calls.count(2) == 3


def test_new_head_on_consistency_check_restarts(monkeypatch):
    """A commit arriving during the final probe must also trigger a restart."""
    pages = iter([
        {"total": 1, "skip": 0, "take": 1,
         "results": [_commit(2, "2026-09-02T00:00:00Z")]},
        {"total": 1, "skip": 0, "take": 1,
         "results": [_commit(3, "2026-09-02T00:01:00Z")]},
        {"total": 1, "skip": 0, "take": 1,
         "results": [_commit(3, "2026-09-02T00:01:00Z")]},
        {"total": 1, "skip": 0, "take": 1,
         "results": [_commit(3, "2026-09-02T00:01:00Z")]},
    ])
    calls = []

    def get(*args, **kwargs):
        calls.append(kwargs.get("params"))
        return FakeResponse(next(pages))

    monkeypatch.setattr(build_feed.requests, "get", get)

    commits = build_feed.fetch_source(
        "Rust",
        datetime(2026, 9, 1, tzinfo=timezone.utc),
    )

    assert [commit["id"] for commit in commits] == [3]
    assert len(calls) == 4


def test_consistency_check_accepts_equivalent_string_id(monkeypatch):
    pages = iter([
        {"total": 1, "skip": 0, "take": 1,
         "results": [_commit(2, "2026-09-02T00:00:00Z")]},
        {"total": 1, "skip": 0, "take": 1,
         "results": [{"id": "2", "created": "2026-09-02T00:00:00Z",
                      "message": "Relevant change 2", "repo": "Rust",
                      "user": {"name": "Tester"}}]},
    ])
    monkeypatch.setattr(
        build_feed.requests,
        "get",
        lambda *args, **kwargs: FakeResponse(next(pages)),
    )

    commits = build_feed.fetch_source(
        "Rust",
        datetime(2026, 9, 1, tzinfo=timezone.utc),
    )

    assert [commit["id"] for commit in commits] == [2]
