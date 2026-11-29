"""Tests for the aria branch: the window, the advertiser filter, retries and REQUEST FAILED."""

from __future__ import annotations

import logging
from datetime import date, timedelta

import pytest

from tap_stackadapt import client
from tap_stackadapt.client import StackadaptRequestError, parse_day
from tap_stackadapt.tap import TapStackadapt

KEY = "k" * 32


class FakeResponse:
    def __init__(self, status: int, body: object, headers: dict | None = None) -> None:
        self.status_code = status
        self._body = body
        self.headers = headers or {}

    def json(self) -> object:
        return self._body


class FakeSession:
    """Answers GETs by path from a script; records each call's params."""

    def __init__(self, answers: dict[str, list[FakeResponse]] | None = None, route=None) -> None:
        self.answers = answers or {}
        self.route = route
        self.calls: list[tuple[str, dict]] = []

    def get(self, url, headers=None, params=None, timeout=None):  # noqa: ANN001, ANN201
        path = url.split("/service/v2", 1)[1]
        self.calls.append((path, dict(params or {})))
        assert headers["X-Authorization"] == KEY
        if self.route:
            return self.route(path, params or {})
        return self.answers[path].pop(0)


CAMPAIGNS = {
    "object": "campaign",
    "page": 1,
    "total_campaigns": 3,
    "data": [
        {"id": 1, "advertiser_id": 10, "name": "A", "conversion_trackers": [{"id": 100, "name": "t100"}, {"id": 101, "name": "t101"}]},
        {"id": 2, "advertiser_id": 10, "name": "B", "conversion_trackers": [{"id": 100, "name": "t100"}]},
        {"id": 3, "advertiser_id": 20, "name": "C", "conversion_trackers": [{"id": 100, "name": "t100"}]},
    ],
}


def tap(**config) -> TapStackadapt:
    return TapStackadapt(config={"api_key": KEY, **config}, parse_env_config=False, validate_config=True)


def stream(t: TapStackadapt, name: str):  # noqa: ANN201
    return t.streams[name]


@pytest.fixture(autouse=True)
def no_sleep(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(client.time, "sleep", lambda s: None)


def test_parse_day() -> None:
    assert parse_day("2026-11-01T00:00:00Z") == date(2026, 11, 1)
    assert parse_day("2026-11-01") == date(2026, 11, 1)
    assert parse_day(None) is None


def test_window_first_run_from_start_date_to_end_date() -> None:
    s = stream(tap(start_date="2026-10-01", end_date="2026-10-31"), "campaign_delivery_stats")
    assert s.window(None) == (date(2026, 10, 1), date(2026, 10, 31))


def test_window_from_bookmark_less_lookback_never_before_start_date() -> None:
    t = tap(start_date="2026-01-01", end_date="2026-11-28", lookback_days=7)
    s = stream(t, "campaign_delivery_stats")
    s.stream_state.update({"replication_key": "date", "replication_key_value": "2026-11-20"})
    s._write_starting_replication_value(None)  # noqa: SLF001 - as a sync does first
    assert s.window(None) == (date(2026, 11, 13), date(2026, 11, 28))
    t2 = tap(start_date="2026-11-18", end_date="2026-11-28", lookback_days=7)
    s2 = stream(t2, "campaign_delivery_stats")
    s2.stream_state.update({"replication_key": "date", "replication_key_value": "2026-11-20"})
    s2._write_starting_replication_value(None)  # noqa: SLF001
    assert s2.window(None)[0] == date(2026, 11, 18)


def test_chunks() -> None:
    s = stream(tap(start_date="2026-10-01"), "campaign_delivery_stats")
    got = list(s.chunks(date(2026, 10, 1), date(2026, 10, 10), 4))
    assert got == [(date(2026, 10, 1), date(2026, 10, 4)), (date(2026, 10, 5), date(2026, 10, 8)), (date(2026, 10, 9), date(2026, 10, 10))]
    assert list(s.chunks(date(2026, 10, 1), date(2026, 10, 10), 0)) == [(date(2026, 10, 1), date(2026, 10, 10))]


def test_delivery_rows_carry_advertiser_and_only_chosen_advertisers() -> None:
    t = tap(start_date="2026-11-01", end_date="2026-11-02", advertiser_ids="10")

    def route(path, params):  # noqa: ANN001, ANN202
        if path == "/campaigns":
            return FakeResponse(200, CAMPAIGNS)
        if path == "/line_items":
            return FakeResponse(200, {"total_line_items": 0, "data": []})
        assert params["id"] in (1, 2)
        return FakeResponse(200, {"stats": [{"date": "2026-11-01", "cost": 1.5}, {"date": "2026-11-02", "cost": 2.0}, {"date": "2026-10-31", "cost": 9}]})

    session = FakeSession(route=route)
    t._requests_session = session  # noqa: SLF001
    s = stream(t, "campaign_delivery_stats")
    s._requests_session = session  # noqa: SLF001
    rows = list(s.get_records(None))
    assert [(r["campaign_id"], r["date"], r["advertiser_id"]) for r in rows] == [(1, "2026-11-01", 10), (1, "2026-11-02", 10), (2, "2026-11-01", 10), (2, "2026-11-02", 10)]
    assert sum(1 for p, _ in session.calls if p == "/campaigns") == 1


def test_conversion_tracker_stats_one_request_per_tracker_rows_per_advertiser() -> None:
    t = tap(start_date="2026-11-01", end_date="2026-11-01")

    def route(path, params):  # noqa: ANN001, ANN202
        if path == "/campaigns":
            return FakeResponse(200, CAMPAIGNS)
        assert params["resource_type"] == "conversion_tracker"
        return FakeResponse(200, {"stats": [{"date": "2026-11-01", "conv": params["id"]}]})

    session = FakeSession(route=route)
    s = stream(t, "conversion_tracker_stats")
    s._requests_session = session  # noqa: SLF001
    rows = list(s.get_records(None))
    assert sorted((r["conversion_tracker_id"], r["advertiser_id"]) for r in rows) == [(100, 10), (100, 20), (101, 10)]
    assert sorted(p["id"] for path, p in session.calls if path == "/delivery") == [100, 101]


def test_retries_then_succeeds() -> None:
    s = stream(tap(start_date="2026-11-01"), "advertisers")
    s._requests_session = FakeSession({"/advertisers": [FakeResponse(429, {}), FakeResponse(503, {}), FakeResponse(200, {"total_advertisers": 1, "data": [{"id": 5, "name": "x"}]})]})  # noqa: SLF001
    assert [r["id"] for r in s.get_records(None)] == [5]


def test_refused_key_raises_with_one_request_failed_line_and_no_key(caplog: pytest.LogCaptureFixture) -> None:
    s = stream(tap(start_date="2026-11-01"), "advertisers")
    s._requests_session = FakeSession({"/advertisers": [FakeResponse(401, {"error": "bad key " + KEY})]})  # noqa: SLF001
    with caplog.at_level(logging.ERROR), pytest.raises(StackadaptRequestError, match="refused the API key"):
        list(s.get_records(None))
    lines = [r.getMessage() for r in caplog.records if "REQUEST FAILED" in r.getMessage()]
    assert len(lines) == 1
    assert KEY not in lines[0]
    assert '"status": 401' in lines[0]


def test_server_errors_raise_after_every_try() -> None:
    s = stream(tap(start_date="2026-11-01"), "advertisers")
    session = FakeSession({"/advertisers": [FakeResponse(500, {}) for _ in range(client.MAX_TRIES)]})
    s._requests_session = session  # noqa: SLF001
    with pytest.raises(StackadaptRequestError, match="answered 500"):
        list(s.get_records(None))
    assert len(session.calls) == client.MAX_TRIES


def test_default_window_without_start_date_is_lookback_from_today() -> None:
    s = stream(tap(lookback_days=3, end_date="2026-11-28"), "campaign_delivery_stats")
    assert s.window(None) == (date(2026, 11, 28) - timedelta(days=3), date(2026, 11, 28))


def test_ended_campaigns_of_line_items_get_their_reports_with_the_row_name() -> None:
    t = tap(start_date="2026-11-01", end_date="2026-11-01", advertiser_ids="10", extra_campaigns="12:10,13:20")
    line_items = {"total_line_items": 2, "data": [
        {"id": 50, "advertiser_id": 10, "all_campaign_ids": [1, 9]},
        {"id": 51, "advertiser_id": 20, "all_campaign_ids": [3, 8]},
        {"id": 52, "advertiser_id": 10, "all_campaign_ids": [7]},
    ]}

    def route(path, params):  # noqa: ANN001, ANN202
        if path == "/campaigns":
            return FakeResponse(200, CAMPAIGNS)
        if path == "/line_items":
            return FakeResponse(200, line_items)
        if params["id"] == 7:
            return FakeResponse(400, {"errors": ["Your account does not have access to the item id 7"]})
        return FakeResponse(200, {"stats": [{"date": "2026-11-01", "campaign": f"row name {params['id']}", "cost": 1}]})

    session = FakeSession(route=route)
    s = stream(t, "campaign_delivery_stats")
    s._requests_session = session  # noqa: SLF001
    rows = {r["campaign_id"]: r for r in s.get_records(None)}
    # Campaign 7 (ended, refused) is skipped; a live campaign's refusal would fail the run.
    # extra_campaigns: 12 (advertiser 10) is read; 13 belongs to an advertiser not chosen.
    assert sorted(rows) == [1, 2, 9, 12]
    assert rows[9]["advertiser_id"] == 10 and rows[9]["campaign"] == "row name 9"
    assert rows[1]["campaign"] == "A"
    # The campaigns stream stays the live list.
    c = stream(t, "campaigns")
    c._requests_session = session  # noqa: SLF001
    assert [r["id"] for r in c.get_records(None)] == [1, 2]


def test_a_live_campaign_refused_fails_the_run() -> None:
    t = tap(start_date="2026-11-01", end_date="2026-11-01")

    def route(path, params):  # noqa: ANN001, ANN202
        if path == "/campaigns":
            return FakeResponse(200, CAMPAIGNS)
        if path == "/line_items":
            return FakeResponse(200, {"total_line_items": 0, "data": []})
        return FakeResponse(400, {"errors": ["no"]})

    s = stream(t, "campaign_delivery_stats")
    s._requests_session = FakeSession(route=route)  # noqa: SLF001
    with pytest.raises(StackadaptRequestError, match="answered 400"):
        list(s.get_records(None))
