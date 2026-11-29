"""REST client handling, including StackadaptStream base class."""

from __future__ import annotations

import json
import time
import typing as t
from datetime import date, datetime, timedelta, timezone

import requests
from singer_sdk.streams import RESTStream

if t.TYPE_CHECKING:
    from singer_sdk.helpers.types import Context

TAP_NAME = "tap-stackadapt"
API_URL = "https://api.stackadapt.com/service/v2"
# Tries per request: 429s, 5xx and dropped connections are tried again, with a growing wait.
MAX_TRIES = 6
MAX_WAIT_SECONDS = 120
REQUEST_TIMEOUT_SECONDS = 300
RETRY_STATUSES = frozenset({408, 409, 425, 429, 500, 502, 503, 504})
# Delivery and device stats are capped by StackAdapt's own date range.
DEFAULT_LOOKBACK_DAYS = 30


class StackadaptRequestError(RuntimeError):
    """A StackAdapt request that failed for good. The message never carries the API key."""

    def __init__(self, message: str, status: int | None = None) -> None:
        super().__init__(message)
        self.status = status


def parse_day(value: t.Any) -> date | None:
    """A config or bookmark value as a day: YYYY-MM-DD or an ISO date-time (its UTC date)."""
    if value in (None, ""):
        return None
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    text = str(value).strip()
    try:
        return datetime.fromisoformat(text.replace("Z", "+00:00")).date()
    except ValueError:
        return date.fromisoformat(text[:10])


def request_failure(
    *,
    stream: str,
    path: str,
    status: int | None,
    params: dict[str, t.Any],
    error: str | None = None,
) -> dict[str, t.Any]:
    """The fields of one REQUEST FAILED line: which request failed and how.

    Only fixed shapes: the tap, stream, path, HTTP status, the resource id and the window's dates,
    and an exception's class name. Never the key, headers or the API's message.
    """
    out: dict[str, t.Any] = {"tap": TAP_NAME, "stream": stream, "path": path, "status": status}
    for key in ("resource_type", "id", "start_date", "end_date", "page"):
        if params.get(key) not in (None, ""):
            out[key] = params[key]
    if error:
        out["error"] = error
    return out


class StackadaptStream(RESTStream):
    """Stackadapt stream class: one GET helper (retries, then raises), the sync window and the
    tap's campaign list."""

    records_jsonpath = "$[*]"

    @property
    def url_base(self) -> str:
        """The REST v2 root (Hotglue configs carry it as api_url)."""
        url = str(self.config.get("api_url") or API_URL).rstrip("/")
        return url if url.endswith("/service/v2") else API_URL

    @property
    def http_headers(self) -> dict:
        headers = {"Accept": "application/json"}
        if self.config.get("user_agent"):
            headers["User-Agent"] = self.config["user_agent"]
        return headers

    # ------------------------------------------------------------------ requests

    def api_get(self, path: str, params: dict[str, t.Any], *, refused_ok: bool = False) -> dict[str, t.Any]:
        """GET url_base + path; retried on 429 / 5xx / connection errors, then raised.

        A request that fails for good logs one REQUEST FAILED line (no key, no message) and
        raises StackadaptRequestError: a run never silently skips a campaign or a tracker.
        refused_ok: a 400/404 (StackAdapt: "does not have access to the item") raises without the
        REQUEST FAILED line; the caller skips that item and says so (an ended campaign a line item
        still names but the key can no longer read).
        """
        url = f"{self.url_base}{path}"
        headers = {**self.http_headers, "X-Authorization": str(self.config.get("api_key") or "")}
        status: int | None = None
        error: str | None = None
        for attempt in range(1, MAX_TRIES + 1):
            wait = min(MAX_WAIT_SECONDS, 2**attempt)
            try:
                response = self.requests_session.get(url, headers=headers, params=params, timeout=REQUEST_TIMEOUT_SECONDS)
            except requests.RequestException as exc:
                status, error = None, type(exc).__name__
            else:
                status, error = response.status_code, None
                if status < 400:
                    try:
                        body = response.json()
                    except ValueError:
                        error = "invalid JSON"
                    else:
                        if isinstance(body, dict):
                            return body
                        error = "not a JSON object"
                    break
                if status not in RETRY_STATUSES:
                    break
                retry_after = response.headers.get("Retry-After")
                if retry_after and retry_after.isdigit():
                    wait = min(MAX_WAIT_SECONDS, max(wait, int(retry_after)))
            if attempt < MAX_TRIES:
                self.logger.warning("stackadapt %s: %s (try %s of %s), waiting %ss", path, status or error, attempt, MAX_TRIES, wait)
                time.sleep(wait)
        if refused_ok and status in (400, 404):
            raise StackadaptRequestError(f"StackAdapt refused {path} ({status})", status)
        detail = request_failure(stream=self.name, path=path, status=status, params=params, error=error)
        # One line, no traceback: the runner reads the last REQUEST FAILED line.
        self.logger.error("REQUEST FAILED %s", json.dumps(detail, sort_keys=True, default=str))
        kind = "refused the API key" if status in (401, 403) else f"answered {status or error}"
        raise StackadaptRequestError(f"StackAdapt {kind} for {path} ({self.name})", status)

    def pages(self, path: str, items_total_key: str, params: dict[str, t.Any] | None = None, page_size: int = 100) -> t.Iterator[dict]:
        """Every item of a paged list (/advertisers, /campaigns, /line_items)."""
        page, seen = 1, 0
        while True:
            body = self.api_get(path, {**(params or {}), "page": page, "page_size": page_size})
            data = body.get("data") or []
            yield from data
            seen += len(data)
            total = body.get(items_total_key)
            if not data or (isinstance(total, int) and seen >= total) or (total is None and len(data) < page_size):
                return
            page += 1
            if page > 1000:
                raise StackadaptRequestError(f"StackAdapt {path}: more than 1000 pages")

    # ------------------------------------------------------------------ what to sync

    def advertiser_filter(self) -> set[int] | None:
        """The advertisers to sync (config advertiser_ids, ids or a comma list), or None: all."""
        raw = self.config.get("advertiser_ids")
        if raw in (None, "", []):
            return None
        values = raw if isinstance(raw, list) else str(raw).split(",")
        ids = {int(str(v).strip()) for v in values if str(v).strip()}
        return ids or None

    def campaigns(self) -> list[dict]:
        """The campaigns the key reaches (StackAdapt lists the live ones), of the chosen
        advertisers; fetched once per run and shared by every stream."""
        cache = getattr(self._tap, "_stackadapt_campaigns", None)
        if cache is None:
            wanted = self.advertiser_filter()
            cache = [
                c
                for c in self.pages("/campaigns", "total_campaigns", page_size=30)
                if c.get("id") and (wanted is None or c.get("advertiser_id") in wanted)
            ]
            self._tap._stackadapt_campaigns = cache  # noqa: SLF001 - the tap's per-run cache
            self.logger.info("stackadapt: %s campaigns to sync", len(cache))
        return cache

    def extra_campaigns(self) -> list[tuple[int, int]]:
        """Config extra_campaigns ("campaign_id:advertiser_id,..."): ended campaigns no StackAdapt
        listing names any more (their line item is gone) whose reports /delivery still answers."""
        out = []
        for part in str(self.config.get("extra_campaigns") or "").split(","):
            if part.strip():
                campaign_id, _, advertiser = part.strip().partition(":")
                out.append((int(campaign_id), int(advertiser)))
        return out

    def report_campaigns(self) -> list[dict]:
        """The campaigns whose daily reports a run reads: the live ones, and every other campaign of
        the chosen advertisers' line items (StackAdapt's /campaigns lists only live campaigns, but
        /delivery still answers for ended ones), so an ended campaign's last days and history load
        too. An ended campaign has its id and advertiser_id only (its name comes on each row)."""
        cache = getattr(self._tap, "_stackadapt_report_campaigns", None)
        if cache is None:
            wanted = self.advertiser_filter()
            cache = list(self.campaigns())
            seen = {c["id"] for c in cache}
            for line_item in self.pages("/line_items", "total_line_items"):
                advertiser = line_item.get("advertiser_id")
                if wanted is not None and advertiser not in wanted:
                    continue
                for campaign_id in line_item.get("all_campaign_ids") or []:
                    if campaign_id and campaign_id not in seen:
                        seen.add(campaign_id)
                        cache.append({"id": campaign_id, "advertiser_id": advertiser, "name": None, "conversion_trackers": []})
            for campaign_id, advertiser in self.extra_campaigns():
                if campaign_id not in seen and (wanted is None or advertiser in wanted):
                    seen.add(campaign_id)
                    cache.append({"id": campaign_id, "advertiser_id": advertiser, "name": None, "conversion_trackers": []})
            self._tap._stackadapt_report_campaigns = cache  # noqa: SLF001 - the tap's per-run cache
            self.logger.info("stackadapt: %s campaigns' reports (%s live)", len(cache), len(self.campaigns()))
        return cache

    def window(self, context: Context | None) -> tuple[date, date]:
        """The days this run reads: from the bookmark less lookback_days (or start_date, the
        first time) to end_date (default today, UTC). Never before start_date."""
        today = datetime.now(timezone.utc).date()
        end = parse_day(self.config.get("end_date")) or today
        lookback = int(self.config.get("lookback_days") if self.config.get("lookback_days") is not None else DEFAULT_LOOKBACK_DAYS)
        start_cfg = parse_day(self.config.get("start_date")) or (end - timedelta(days=lookback))
        start = start_cfg
        if self.replication_key:
            bookmark = parse_day(self.get_starting_replication_key_value(context))
            if bookmark:
                start = max(start_cfg, bookmark - timedelta(days=lookback))
        return min(start, end), end

    def chunks(self, start: date, end: date, chunk_days: int) -> t.Iterator[tuple[date, date]]:
        """[start, end] in windows of chunk_days days (0: one window)."""
        if chunk_days <= 0:
            yield start, end
            return
        current = start
        while current <= end:
            last = min(current + timedelta(days=chunk_days - 1), end)
            yield current, last
            current = last + timedelta(days=1)

    def get_records(self, context: Context | None) -> t.Iterable[dict[str, t.Any]]:  # pragma: no cover - each stream has its own
        raise NotImplementedError
