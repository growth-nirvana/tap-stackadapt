# tap-stackadapt

`tap-stackadapt` is a Singer tap for Stackadapt.

Built with the [Meltano Tap SDK](https://sdk.meltano.com) for Singer Taps.

<!--

Developer TODO: Update the below as needed to correctly describe the install procedure. For instance, if you do not have a PyPI repo, or if you want users to directly install from your git repo, you can modify this step as appropriate.

## Installation

Install from PyPI:

```bash
pipx install tap-stackadapt
```

Install from GitHub:

```bash
pipx install git+https://github.com/ORG_NAME/tap-stackadapt.git@main
```

-->

## Aria branch

The `aria` branch is what the Aria runner installs (tags `v1.2.0-aria.N`); Hotglue installs `main`
tags, which this branch leaves alone. On top of v1.2.0:

- A request that fails for good (after 6 tries on 429, 5xx and dropped connections) raises after
  one `REQUEST FAILED {json}` line: tap, stream, path, status, resource id and window. Never the
  key or the API's message. v1.2.0 logged a warning and skipped the campaign or tracker.
- Daily reports read from each stream's bookmark less `lookback_days` (the first time:
  `start_date`) to `end_date` (default today, UTC).
- `advertiser_ids` (a comma list) keeps only those advertisers; every report row carries its
  `advertiser_id`.
- Daily delivery and device reports also read every campaign of the advertisers' line items
  (`/line_items` `all_campaign_ids`): `/campaigns` lists only live campaigns, but `/delivery` still
  answers for ended ones, so their history and last days load too. One the key can't read is
  skipped after a `CAMPAIGN SKIPPED` line. `extra_campaigns` (`campaign_id:advertiser_id,...`) adds
  ended campaigns no listing names any more.
- The campaign list is read once per run. `conversion_tracker_stats` asks once per tracker and
  writes the rows for each advertiser whose campaigns carry the tracker (key: advertiser_id,
  conversion_tracker_id, date).

## Configuration

### Accepted Config Options

<!--
Developer TODO: Provide a list of config options accepted by the tap.

This section can be created by copy-pasting the CLI output from:

```
tap-stackadapt --about --format=markdown
```
-->

A full list of supported settings and capabilities for this
tap is available by running:

```bash
tap-stackadapt --about
```

### Configure using environment variables

This Singer tap will automatically import any environment variables within the working directory's
`.env` if the `--config=ENV` is provided, such that config values will be considered if a matching
environment variable is set either in the terminal context or in the `.env` file.

### Source Authentication and Authorization

<!--
Developer TODO: If your tap requires special access on the source system, or any special authentication requirements, provide those here.
-->

## Usage

You can easily run `tap-stackadapt` by itself or in a pipeline using [Meltano](https://meltano.com/).

### Executing the Tap Directly

```bash
tap-stackadapt --version
tap-stackadapt --help
tap-stackadapt --config CONFIG --discover > ./catalog.json
```

## Developer Resources

Follow these instructions to contribute to this project.

### Initialize your Development Environment

Prerequisites:

- Python 3.9+
- [uv](https://docs.astral.sh/uv/)

```bash
uv sync
```

### Create and Run Tests

Create tests within the `tests` subfolder and
then run:

```bash
uv run pytest
```

You can also test the `tap-stackadapt` CLI interface directly using `uv run`:

```bash
uv run tap-stackadapt --help
```

### Testing with [Meltano](https://www.meltano.com)

_**Note:** This tap will work in any Singer environment and does not require Meltano.
Examples here are for convenience and to streamline end-to-end orchestration scenarios._

<!--
Developer TODO:
Your project comes with a custom `meltano.yml` project file already created. Open the `meltano.yml` and follow any "TODO" items listed in
the file.
-->

Next, install Meltano (if you haven't already) and any needed plugins:

```bash
# Install meltano
pipx install meltano
# Initialize meltano within this directory
cd tap-stackadapt
meltano install
```

Now you can test and orchestrate using Meltano:

```bash
# Test invocation:
meltano invoke tap-stackadapt --version

# OR run a test ELT pipeline:
meltano run tap-stackadapt target-jsonl
```

### SDK Dev Guide

See the [dev guide](https://sdk.meltano.com/en/latest/dev_guide.html) for more instructions on how to use the SDK to
develop your own taps and targets.
