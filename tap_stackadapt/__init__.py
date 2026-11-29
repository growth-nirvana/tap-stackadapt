"""Tap for Stackadapt."""

import time

# The run's id: a Unix timestamp taken when the tap starts, on every record.
RUN_ID = int(time.time())

__all__ = ["RUN_ID"]
