"""Stackadapt tap class."""

from __future__ import annotations

from singer_sdk import Tap
from singer_sdk import typing as th  # JSON schema typing helpers

from tap_stackadapt import streams


class TapStackadapt(Tap):
    """Stackadapt tap class."""

    name = "tap-stackadapt"

    config_jsonschema = th.PropertiesList(
        th.Property(
            "api_key",
            th.StringType(nullable=False),
            required=True,
            secret=True,  # Flag config as protected.
            title="API Key",
            description="The API key to authenticate against StackAdapt API",
        ),
        th.Property(
            "start_date",
            th.DateTimeType(nullable=True),
            description="The earliest record date to sync",
        ),
        th.Property(
            "end_date",
            th.DateTimeType(nullable=True),
            description="The last day to sync (default: today, UTC). A history pull of one window stops there.",
        ),
        th.Property(
            "advertiser_ids",
            th.StringType(nullable=True),
            description="Only these advertisers (a comma list of ids). Empty: every advertiser the key reaches.",
        ),
        th.Property(
            "extra_campaigns",
            th.StringType(nullable=True),
            description=(
                "Ended campaigns whose reports to read too, as campaign_id:advertiser_id,...: campaigns no"
                " StackAdapt listing names any more (their line item is gone)"
            ),
        ),
        th.Property(
            "api_url",
            th.StringType(nullable=False),
            title="API URL",
            default="https://api.stackadapt.com/service/v2",
            description="The StackAdapt REST API v2 root",
        ),
        th.Property(
            "chunk_days",
            th.IntegerType(nullable=False),
            title="Chunk Days",
            default=0,
            description="Number of days per request when chunking stats queries (0 to request the entire range)",
        ),
        th.Property(
            "lookback_days",
            th.IntegerType(nullable=False),
            title="Lookback Days",
            default=30,
            description=(
                "Days read again before each daily report's bookmark (StackAdapt restates conversions);"
                " with no start_date and no bookmark, the days read back from end_date"
            ),
        ),
        th.Property(
            "user_agent",
            th.StringType(nullable=True),
            description=(
                "A custom User-Agent header to send with each request. Default is "
                "'<tap_name>/<tap_version>'"
            ),
        ),
    ).to_dict()

    def discover_streams(self) -> list[streams.StackadaptStream]:
        """Return a list of discovered streams.

        Returns:
            A list of discovered streams.
        """
        return [
            streams.CampaignsStream(self),
            streams.AdvertisersStream(self),
            streams.CampaignDeviceStatsStream(self),
            streams.CampaignDeliveryStatsStream(self),
            streams.CampaignConversionTrackerDeliveryStatsStream(self),
            streams.ConversionTrackerStatsStream(self),
        ]


if __name__ == "__main__":
    TapStackadapt.cli()
