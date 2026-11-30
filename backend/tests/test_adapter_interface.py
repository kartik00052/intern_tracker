import pytest

from app.crawler.spiders.base import BaseSourceAdapter
from app.crawler.spiders.greenhouse import GreenhouseAdapter
from app.crawler.spiders.lever import LeverAdapter


@pytest.mark.parametrize("cls", [GreenhouseAdapter, LeverAdapter])
def test_adapter_has_required_interface(cls) -> None:
    adapter = cls()
    assert isinstance(adapter, BaseSourceAdapter)
    assert hasattr(adapter, "ats_name")
    assert hasattr(adapter, "discover_jobs")
    assert hasattr(adapter, "parse_job")
    assert hasattr(adapter, "collect")
