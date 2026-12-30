from datetime import datetime, timezone

import pytest

from app.config import Settings
from app.seed import seed
from app.store import MemoryStore

# Fixed clock for the tests, so windows and seeded runs are deterministic.
ANCHOR = datetime(2026, 12, 30, 12, 0, tzinfo=timezone.utc)
TENANT = "tenant-demo"


@pytest.fixture
def store() -> MemoryStore:
    s = MemoryStore()
    seed(s, anchor=ANCHOR)
    return s


@pytest.fixture
def settings() -> Settings:
    return Settings(model_provider="offline", metrics_sink="none")
