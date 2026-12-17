"""Tests for the alternative-airport suggestions."""

import pytest

from fli.core.alternatives import (
    _CITIES,
    _DOMESTIC_ONLY,
    _NEARBY_REGIONS,
    NEARBY,
    SAME_CITY,
    alternatives_for,
)
from fli.core.durations import format_duration
from fli.models import Airport


def _codes(code: str, relation: str | None = None) -> list[str]:
    return [a.code for a in alternatives_for(code) if relation in (None, a.relation)]


def test_every_listed_airport_exists():
    listed = {c for airports in _CITIES.values() for c in airports}
    listed |= {c for _, region, _ in _NEARBY_REGIONS for c in region}
    listed |= set(_DOMESTIC_ONLY)
    assert [c for c in sorted(listed) if c not in Airport.__members__] == []


def test_rio_suggests_sao_paulo_and_belo_horizonte_not_domestic_airports():
    assert _codes("GIG") == ["GRU", "VCP", "CNF"]
    assert set(_codes("GIG", SAME_CITY)) == set()
    assert "SDU" not in _codes("GIG")


def test_from_a_domestic_airport_the_city_airport_is_suggested():
    assert _codes("SDU", SAME_CITY) == ["GIG"]
    assert "CGH" not in _codes("GRU")


def test_paris_same_city_then_nearby():
    assert _codes("CDG", SAME_CITY) == ["ORY"]
    assert _codes("CDG", NEARBY) == ["BRU", "AMS", "LHR"]


def test_never_suggests_itself_and_is_case_insensitive():
    assert "GIG" not in _codes("gig")
    assert _codes("gig") == _codes("GIG")


def test_unknown_airport_has_no_suggestions():
    assert alternatives_for("XXX") == []


@pytest.mark.parametrize(("minutes", "text"), [(65, "1h 5m"), (885, "14h 45m"), (0, "0h 0m")])
def test_format_duration(minutes, text):
    assert format_duration(minutes) == text
