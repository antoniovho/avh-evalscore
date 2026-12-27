"""Bounded arena execution and recovery of work abandoned by a worker."""

from datetime import timedelta

# Allow one minute to persist a timeout before another worker can reclaim it.
ARENA_TIMEOUT_SECONDS = 14 * 60
ARENA_LEASE = timedelta(minutes=15)
