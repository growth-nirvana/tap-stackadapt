"""Stream type classes for tap-stackadapt (StackAdapt REST API v2)."""

from __future__ import annotations

import typing as t
from datetime import date, datetime, timedelta

from singer_sdk import typing as th  # JSON Schema typing helpers

from tap_stackadapt import RUN_ID
from tap_stackadapt.client import StackadaptRequestError, StackadaptStream

if t.TYPE_CHECKING:
    from singer_sdk.helpers.types import Context

# The daily delivery metrics StackAdapt's /delivery and /insights return (and the order the
# tables have had since v1.0.0).
DELIVERY_METRICS: list[tuple[str, type, str]] = [
    ("imp", th.IntegerType, "Impressions"),
    ("click", th.IntegerType, "Clicks"),
    ("cost", th.NumberType, "Cost"),
    ("revenue", th.NumberType, "Revenue"),
    ("conv", th.IntegerType, "Conversions"),
    ("conv_click", th.IntegerType, "Click-through conversions"),
    ("conv_imp_derived", th.IntegerType, "Impression-derived conversions"),
    ("conv_rev", th.NumberType, "Conversion revenue"),
    ("conv_cookie", th.IntegerType, "Cookie-based conversions"),
    ("conv_ip", th.IntegerType, "IP-based conversions"),
    ("s_conv", th.IntegerType, "Server-side conversions"),
    ("conv_click_time_avg", th.NumberType, "Average click-to-conversion time"),
    ("conv_imp_time_avg", th.NumberType, "Average impression-to-conversion time"),
    ("time_on_site", th.IntegerType, "Time on site"),
    ("page_time", th.IntegerType, "Page time"),
    ("page_time_15_s", th.IntegerType, "15-second page views"),
    ("atos", th.NumberType, "Average time on site"),
    ("period_unique_ip", th.IntegerType, "Period unique IPs"),
    ("page_start", th.IntegerType, "Page starts"),
    ("vcomp_0", th.IntegerType, "0% view completions"),
    ("vcomp_25", th.IntegerType, "25% view completions"),
    ("vcomp_50", th.IntegerType, "50% view completions"),
    ("vcomp_75", th.IntegerType, "75% view completions"),
    ("vcomp_95", th.IntegerType, "95% view completions"),
    ("vcomp_rate", th.NumberType, "View completion rate"),
    ("view_percent", th.NumberType, "View percentage"),
    ("acomp_0", th.IntegerType, "0% audio completions"),
    ("acomp_25", th.IntegerType, "25% audio completions"),
    ("acomp_50", th.IntegerType, "50% audio completions"),
    ("acomp_75", th.IntegerType, "75% audio completions"),
    ("acomp_95", th.IntegerType, "95% audio completions"),
    ("ctr", th.NumberType, "Click-through rate"),
    ("cvr", th.NumberType, "Conversion rate"),
    ("click_cvr", th.NumberType, "Click conversion rate"),
    ("imp_cvr", th.NumberType, "Impression conversion rate"),
    ("ecpa", th.NumberType, "Effective cost per acquisition"),
    ("ecpc", th.NumberType, "Effective cost per click"),
    ("ecpe", th.NumberType, "Effective cost per engagement"),
    ("ecpm", th.NumberType, "Effective cost per mille"),
    ("ecpv", th.NumberType, "Effective cost per view"),
    ("engage_rate", th.NumberType, "Engagement rate"),
]

TRACKER_METRICS: list[tuple[str, type, str]] = [
    ("imp", th.IntegerType, "Impressions"),
    ("click", th.IntegerType, "Clicks"),
    ("cost", th.NumberType, "Cost"),
    ("revenue", th.NumberType, "Revenue"),
    ("conv", th.IntegerType, "Conversions"),
    ("s_conv", th.IntegerType, "Server-side conversions"),
    ("sconv_click", th.IntegerType, "Server-side click conversions"),
    ("sconv_imp", th.IntegerType, "Server-side impression conversions"),
    ("uniq_conv", th.IntegerType, "Unique conversions"),
    ("atos", th.NumberType, "Average time on site"),
    ("atos_units", th.IntegerType, "Time on site units"),
    ("page_time", th.IntegerType, "Page time"),
    ("page_time_units", th.IntegerType, "Page time units"),
    ("ctr", th.NumberType, "Click-through rate"),
    ("cvr", th.NumberType, "Conversion rate"),
    ("click_cvr", th.NumberType, "Click conversion rate"),
    ("ecpa", th.NumberType, "Effective cost per acquisition"),
    ("ecpc", th.NumberType, "Effective cost per click"),
    ("ecpcl", th.NumberType, "Effective cost per click landing"),
    ("ecpe", th.NumberType, "Effective cost per engagement"),
    ("ecpm", th.NumberType, "Effective cost per mille"),
    ("ecpv", th.NumberType, "Effective cost per view"),
    ("ltr", th.NumberType, "Landing to registration rate"),
    ("profit", th.NumberType, "Profit"),
    ("rcpa", th.NumberType, "Revenue cost per acquisition"),
    ("rcpc", th.NumberType, "Revenue cost per click"),
    ("rcpcl", th.NumberType, "Revenue cost per click landing"),
    ("rcpe", th.NumberType, "Revenue cost per engagement"),
    ("rcpm", th.NumberType, "Revenue cost per mille"),
    ("rcpv", th.NumberType, "Revenue cost per view"),
    ("tp_cpc_cost", th.NumberType, "Third-party CPC cost"),
    ("tp_cpm_cost", th.NumberType, "Third-party CPM cost"),
]

ADVERTISER_ID = th.Property("advertiser_id", th.IntegerType, description="Advertiser ID (the campaign's advertiser)")
RUN_ID_PROPERTY = th.Property("run_id", th.IntegerType, description="Extraction run ID")


def _metrics(metrics: list[tuple[str, type, str]]) -> list[th.Property]:
    return [th.Property(name, kind, description=text) for name, kind, text in metrics]


def _day(value: t.Any) -> date | None:
    try:
        return datetime.strptime(str(value), "%Y-%m-%d").date()
    except (TypeError, ValueError):
        return None


class CampaignsStream(StackadaptStream):
    """Campaigns the key reaches (StackAdapt lists the live ones)."""

    name = "campaigns"
    path = "/campaigns"
    primary_keys: t.ClassVar[list[str]] = ["id"]
    replication_key = None

    schema = th.PropertiesList(
        th.Property("id", th.IntegerType, description="Campaign ID"),
        th.Property("advertiser_id", th.IntegerType, description="Advertiser ID"),
        th.Property("budget", th.NumberType, description="Campaign budget"),
        th.Property("name", th.StringType, description="Campaign name"),
        th.Property("status", th.ObjectType(
            th.Property("code", th.StringType, description="Status code"),
            th.Property("description", th.StringType, description="Status description"),
        ), description="Campaign status"),
        th.Property("conversion_trackers", th.ArrayType(
            th.ObjectType(
                th.Property("id", th.IntegerType, description="Conversion tracker ID"),
                th.Property("name", th.StringType, description="Conversion tracker name"),
                th.Property("description", th.StringType, description="Conversion tracker description"),
                th.Property("user_id", th.IntegerType, description="User ID who created the tracker"),
                th.Property("conv_type", th.StringType, description="Conversion type (e.g., 'imp')"),
                th.Property("post_time", th.DateTimeType, description="Post time"),
                th.Property("count_type", th.StringType, description="Count type (e.g., 'once')"),
            )
        ), description="Array of conversion trackers for this campaign"),
        th.Property("created_at", th.DateTimeType, description="Creation timestamp"),
        th.Property("updated_at", th.DateTimeType, description="Last update timestamp"),
        RUN_ID_PROPERTY,
    ).to_dict()

    def get_records(self, context: Context | None) -> t.Iterable[dict[str, t.Any]]:
        for campaign in self.campaigns():
            yield {**campaign, "run_id": RUN_ID}


class AdvertisersStream(StackadaptStream):
    """Advertisers the key reaches (the chosen ones when advertiser_ids is set)."""

    name = "advertisers"
    path = "/advertisers"
    primary_keys: t.ClassVar[list[str]] = ["id"]
    replication_key = None

    schema = th.PropertiesList(
        th.Property("id", th.IntegerType, description="Advertiser ID"),
        th.Property("name", th.StringType, description="Advertiser name"),
        th.Property("status", th.ObjectType(
            th.Property("code", th.StringType, description="Status code"),
            th.Property("description", th.StringType, description="Status description"),
        ), description="Advertiser status"),
        th.Property("created_at", th.DateTimeType, description="Creation timestamp"),
        th.Property("updated_at", th.DateTimeType, description="Last update timestamp"),
        RUN_ID_PROPERTY,
    ).to_dict()

    def get_records(self, context: Context | None) -> t.Iterable[dict[str, t.Any]]:
        wanted = self.advertiser_filter()
        for advertiser in self.pages("/advertisers", "total_advertisers"):
            if advertiser.get("id") and (wanted is None or advertiser["id"] in wanted):
                yield {**advertiser, "run_id": RUN_ID}


class _DailyStatsStream(StackadaptStream):
    """A daily report over the run's window (see StackadaptStream.window)."""

    replication_key = "date"
    is_sorted = False

    def ended_campaign_get(self, campaign: dict, params: dict[str, t.Any]) -> dict[str, t.Any] | None:
        """The campaign's report; None for an ended campaign (no name: from a line item) the key
        can't read, after one CAMPAIGN SKIPPED line. A live campaign's refusal fails the run."""
        if campaign.get("name") is not None:
            return self.api_get(self.path, params)
        try:
            return self.api_get(self.path, params, refused_ok=True)
        except StackadaptRequestError as exc:
            if exc.status not in (400, 404):
                raise
            skipped = self._tap.__dict__.setdefault("_stackadapt_skipped", set())
            if campaign["id"] not in skipped:
                skipped.add(campaign["id"])
                self.logger.warning(
                    "CAMPAIGN SKIPPED stream=%s campaign=%s advertiser=%s status=%s: an ended campaign of a line item the key can't read",
                    self.name, campaign["id"], campaign.get("advertiser_id"), exc.status,
                )
            return None

    def in_window(self, row: dict, start: date, end: date) -> bool:
        day = _day(row.get("date"))
        return day is not None and start <= day <= end

    def follow(self, params: dict[str, t.Any], body: dict[str, t.Any]) -> t.Iterator[dict[str, t.Any]]:
        """The response's stats, and the next pages' when StackAdapt says there are more."""
        page = 1
        while True:
            yield from body.get("stats") or []
            pagination = body.get("pagination") or {}
            current = pagination.get("page") or pagination.get("current_page") or page
            total_pages = pagination.get("total_pages") or pagination.get("totalPages")
            next_page = pagination.get("next_page") or pagination.get("nextPage")
            if not next_page and (pagination.get("has_next") or pagination.get("has_next_page") or (total_pages and current < total_pages)):
                next_page = current + 1
            if not next_page or next_page <= page:
                return
            page = int(next_page)
            body = self.api_get(self.path, {**params, "page": page})


class CampaignDeviceStatsStream(_DailyStatsStream):
    """Each campaign's stats by device type, one day at a time (StackAdapt's /insights)."""

    name = "campaign_device_stats"
    path = "/insights"
    primary_keys: t.ClassVar[list[str]] = ["campaign_id", "date", "devicetype"]

    schema = th.PropertiesList(
        th.Property("campaign_id", th.IntegerType, description="Campaign ID"),
        th.Property("date", th.DateType, description="Date of the statistics"),
        th.Property("devicetype", th.StringType, description="Device type"),
        th.Property("campaign", th.StringType, description="Campaign name"),
        th.Property("campaign_type", th.StringType, description="Campaign type"),
        th.Property("line_item", th.StringType, description="Line item name"),
        th.Property("sub_advertiser", th.StringType, description="Sub-advertiser"),
        th.Property("campaign_custom_fields", th.ArrayType(th.StringType()), description="Campaign custom fields"),
        *_metrics(DELIVERY_METRICS),
        RUN_ID_PROPERTY,
        ADVERTISER_ID,
    ).to_dict()

    def get_records(self, context: Context | None) -> t.Iterable[dict[str, t.Any]]:
        start, end = self.window(context)
        day = start
        while day <= end:
            text = day.isoformat()
            for campaign in self.report_campaigns():
                params = {
                    "resource_type": "campaign",
                    "type": "devices",
                    "id": campaign["id"],
                    "date_range_type": "custom",
                    "start_date": text,
                    "end_date": text,
                }
                body = self.ended_campaign_get(campaign, params)
                if body is None:
                    continue
                for row in self.follow(params, body):
                    # /insights returns no date: the day asked for is the row's day.
                    yield {
                        **row,
                        "campaign_id": campaign["id"],
                        "campaign": campaign.get("name") or row.get("campaign") or "",
                        "advertiser_id": campaign.get("advertiser_id"),
                        "date": text,
                        "run_id": RUN_ID,
                    }
            day += timedelta(days=1)


class CampaignDeliveryStatsStream(_DailyStatsStream):
    """Each campaign's daily delivery (StackAdapt's /delivery, type daily)."""

    name = "campaign_delivery_stats"
    path = "/delivery"
    primary_keys: t.ClassVar[list[str]] = ["campaign_id", "date"]

    schema = th.PropertiesList(
        th.Property("campaign_id", th.IntegerType, description="Campaign ID"),
        th.Property("date", th.DateType, description="Date of the statistics"),
        th.Property("campaign", th.StringType, description="Campaign name"),
        *_metrics(DELIVERY_METRICS),
        RUN_ID_PROPERTY,
        ADVERTISER_ID,
    ).to_dict()

    def get_records(self, context: Context | None) -> t.Iterable[dict[str, t.Any]]:
        start, end = self.window(context)
        for first, last in self.chunks(start, end, int(self.config.get("chunk_days") or 0)):
            for campaign in self.report_campaigns():
                params = {
                    "resource_type": "campaign",
                    "type": "daily",
                    "id": campaign["id"],
                    "date_range_type": "custom",
                    "start_date": first.isoformat(),
                    "end_date": last.isoformat(),
                }
                body = self.ended_campaign_get(campaign, params)
                if body is None:
                    continue
                seen: set[str] = set()
                for row in self.follow(params, body):
                    if not self.in_window(row, first, last) or row["date"] in seen:
                        continue
                    seen.add(row["date"])
                    yield {
                        **row,
                        "campaign_id": campaign["id"],
                        "campaign": campaign.get("name") or row.get("campaign") or "",
                        "advertiser_id": campaign.get("advertiser_id"),
                        "run_id": RUN_ID,
                    }


class CampaignConversionTrackerDeliveryStatsStream(_DailyStatsStream):
    """Each campaign's daily delivery, once per conversion tracker on the campaign.

    StackAdapt ignores conversion_tracker_id on a campaign's /delivery, so every tracker row of a
    campaign-day carries the campaign's totals (conversion_tracker_stats has each tracker's own).
    Kept as Growth Nirvana's models read it.
    """

    name = "campaign_conversion_tracker_delivery_stats"
    path = "/delivery"
    primary_keys: t.ClassVar[list[str]] = ["campaign_id", "conversion_tracker_id", "date"]

    schema = th.PropertiesList(
        th.Property("campaign_id", th.IntegerType, description="Campaign ID"),
        th.Property("conversion_tracker_id", th.IntegerType, description="Conversion tracker ID"),
        th.Property("date", th.DateType, description="Date of the statistics"),
        th.Property("campaign", th.StringType, description="Campaign name"),
        th.Property("conversion_tracker_name", th.StringType, description="Conversion tracker name"),
        th.Property("conversion_tracker_description", th.StringType, description="Conversion tracker description"),
        *_metrics(DELIVERY_METRICS),
        RUN_ID_PROPERTY,
        ADVERTISER_ID,
    ).to_dict()

    def get_records(self, context: Context | None) -> t.Iterable[dict[str, t.Any]]:
        start, end = self.window(context)
        for first, last in self.chunks(start, end, int(self.config.get("chunk_days") or 0)):
            for campaign in self.campaigns():
                for tracker in campaign.get("conversion_trackers") or []:
                    if not tracker.get("id"):
                        continue
                    params = {
                        "resource_type": "campaign",
                        "type": "daily",
                        "id": campaign["id"],
                        "date_range_type": "custom",
                        "start_date": first.isoformat(),
                        "end_date": last.isoformat(),
                        "conversion_tracker_id": tracker["id"],
                    }
                    seen: set[str] = set()
                    for row in self.follow(params, self.api_get(self.path, params)):
                        if not self.in_window(row, first, last) or row["date"] in seen:
                            continue
                        seen.add(row["date"])
                        yield {
                            **row,
                            "campaign_id": campaign["id"],
                            "campaign": campaign.get("name") or row.get("campaign") or "",
                            "conversion_tracker_id": tracker["id"],
                            "conversion_tracker_name": tracker.get("name", ""),
                            "conversion_tracker_description": tracker.get("description", ""),
                            "advertiser_id": campaign.get("advertiser_id"),
                            "run_id": RUN_ID,
                        }


class ConversionTrackerStatsStream(_DailyStatsStream):
    """Each conversion tracker's own daily stats (/delivery, resource_type conversion_tracker),
    per advertiser whose campaigns carry the tracker: one request per tracker, its rows given to
    each of those advertisers."""

    name = "conversion_tracker_stats"
    path = "/delivery"
    primary_keys: t.ClassVar[list[str]] = ["advertiser_id", "conversion_tracker_id", "date"]

    schema = th.PropertiesList(
        th.Property("conversion_tracker_id", th.IntegerType, description="Conversion tracker ID"),
        th.Property("date", th.DateType, description="Date of the statistics"),
        th.Property("conversion_tracker_name", th.StringType, description="Conversion tracker name"),
        th.Property("conversion_tracker_description", th.StringType, description="Conversion tracker description"),
        *_metrics(TRACKER_METRICS),
        RUN_ID_PROPERTY,
        ADVERTISER_ID,
    ).to_dict()

    def trackers(self) -> list[tuple[dict, list[int]]]:
        """Each tracker on the chosen campaigns, with the advertisers whose campaigns carry it."""
        found: dict[int, tuple[dict, list[int]]] = {}
        for campaign in self.campaigns():
            for tracker in campaign.get("conversion_trackers") or []:
                tid = tracker.get("id")
                if not tid:
                    continue
                entry = found.setdefault(tid, (tracker, []))
                advertiser = campaign.get("advertiser_id")
                if advertiser not in entry[1]:
                    entry[1].append(advertiser)
        return list(found.values())

    def get_records(self, context: Context | None) -> t.Iterable[dict[str, t.Any]]:
        start, end = self.window(context)
        trackers = self.trackers()
        for first, last in self.chunks(start, end, int(self.config.get("chunk_days") or 0)):
            for tracker, advertisers in trackers:
                params = {
                    "resource_type": "conversion_tracker",
                    "type": "daily",
                    "id": tracker["id"],
                    "date_range_type": "custom",
                    "start_date": first.isoformat(),
                    "end_date": last.isoformat(),
                }
                seen: set[str] = set()
                for row in self.follow(params, self.api_get(self.path, params)):
                    if not self.in_window(row, first, last) or row["date"] in seen:
                        continue
                    seen.add(row["date"])
                    for advertiser in advertisers:
                        yield {
                            **row,
                            "conversion_tracker_id": tracker["id"],
                            "conversion_tracker_name": tracker.get("name", ""),
                            "conversion_tracker_description": tracker.get("description", ""),
                            "advertiser_id": advertiser,
                            "run_id": RUN_ID,
                        }
