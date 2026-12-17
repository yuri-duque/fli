"""Tests for travel-time fields and the compare_alternatives tool (no network)."""

from __future__ import annotations

from unittest.mock import MagicMock

import pytest

from fli.mcp import server
from fli.mcp.server import (
    FlightSearchParams,
    _execute_compare_alternatives,
    _serialize_flight_result,
    _travel_time_fields,
)


def _flight(duration, stops=1, price=1000.0):
    f = MagicMock()
    f.price = price
    f.currency = "BRL"
    f.duration = duration
    f.stops = stops
    f.legs = []
    f.layovers = None
    return f


class TestTravelTime:
    def test_one_way_fields(self):
        out = _serialize_flight_result(_flight(885), is_round_trip=False)
        assert out["travel_time_minutes"] == 885
        assert out["travel_time"] == "14h 45m"
        assert out["stops"] == 1

    def test_round_trip_is_per_direction_not_summed(self):
        out = _serialize_flight_result((_flight(885), _flight(1000, stops=2)), is_round_trip=True)
        assert out["outbound_travel_time"] == "14h 45m"
        assert out["outbound_stops"] == 1
        assert out["return_travel_time"] == "16h 40m"
        assert out["return_stops"] == 2
        assert "travel_time" not in out

    def test_multi_city_lists_each_segment(self):
        legs = (_flight(60), _flight(120), _flight(180))
        out = _travel_time_fields(list(legs), is_round_trip=False)
        assert [s["travel_time"] for s in out["segments_travel_time"]] == [
            "1h 0m",
            "2h 0m",
            "3h 0m",
        ]
        assert [s["segment"] for s in out["segments_travel_time"]] == [1, 2, 3]

    def test_flight_without_integer_duration_adds_nothing(self):
        flight = MagicMock()  # duration is a MagicMock, not an int
        assert _travel_time_fields([flight], is_round_trip=False) == {}


def _fake_result(price, minutes=800):
    return {
        "success": True,
        "flights": [
            {"price": price, "currency": "BRL", "travel_time_minutes": minutes + 100},
            {"price": price + 50, "currency": "BRL", "travel_time_minutes": minutes},
        ],
    }


@pytest.fixture
def fake_search(monkeypatch):
    """Replace the network search; prices come from a {(origin, destination): price} table."""
    calls = []
    prices = {}

    def fake(params):
        calls.append((params.origin, params.destination, params.sort_by))
        price = prices.get((params.origin, params.destination))
        if price is None:
            return {"success": False, "error": "boom", "flights": []}
        return _fake_result(price)

    monkeypatch.setattr(server, "_execute_flight_search", fake)
    return calls, prices


def _params(**kw):
    return FlightSearchParams(
        origin=kw.pop("origin", "GIG"),
        destination=kw.pop("destination", "CDG"),
        departure_date="2027-03-08",
        return_date="2027-03-16",
        **kw,
    )


class TestCompareAlternatives:
    def test_ranks_by_price_with_savings_against_base(self, fake_search):
        _, prices = fake_search
        prices.update({("GIG", "CDG"): 5900.0, ("GRU", "CDG"): 4100.0, ("VCP", "CDG"): 5000.0})
        out = _execute_compare_alternatives(_params(), None, None)
        assert out["success"] is True
        rows = out["comparison"]
        assert [(r["origin"], r["rank"]) for r in rows] == [("GRU", 1), ("VCP", 2), ("GIG", 3)]
        assert rows[0]["savings_vs_base"] == 1800.0
        assert rows[0]["savings_pct"] == 30.5
        assert rows[2]["is_base"] is True and "savings_vs_base" not in rows[2]
        assert out["base_price"] == 5900.0

    def test_failed_pairs_are_reported_not_hidden(self, fake_search):
        _, prices = fake_search
        prices[("GIG", "CDG")] = 5900.0
        out = _execute_compare_alternatives(_params(), None, None)
        assert {f["origin"] for f in out["failed"]} >= {"GRU", "VCP", "CNF"}
        assert len(out["comparison"]) == 1

    def test_nearby_origin_note_warns_about_the_extra_trip(self, fake_search):
        _, prices = fake_search
        prices.update({("GIG", "CDG"): 5900.0, ("GRU", "CDG"): 4100.0})
        out = _execute_compare_alternatives(_params(), None, None)
        gru = next(r for r in out["comparison"] if r["origin"] == "GRU")
        assert any("separate domestic" in n for n in gru["notes"])
        assert "notes" not in next(r for r in out["comparison"] if r["is_base"])

    def test_airports_named_by_the_user_carry_no_transfer_note(self, fake_search):
        _, prices = fake_search
        prices.update({("GIG", "CDG"): 5900.0, ("GRU", "CDG"): 4100.0, ("BSB", "CDG"): 4500.0})
        out = _execute_compare_alternatives(_params(), ["GRU", "BSB"], [])
        assert all("notes" not in r for r in out["comparison"])

    def test_suggested_nearby_origin_is_annotated_with_the_extra_trip(self, fake_search):
        _, prices = fake_search
        prices.update({("GIG", "CDG"): 5900.0, ("CNF", "CDG"): 5000.0})
        out = _execute_compare_alternatives(_params(), None, [])
        cnf = next(r for r in out["comparison"] if r["origin"] == "CNF")
        assert "separate domestic" in cnf["notes"][0]

    def test_same_city_destination_is_not_called_a_different_city(self, fake_search):
        _, prices = fake_search
        prices.update({("GIG", "CDG"): 5900.0, ("GIG", "ORY"): 5000.0})
        out = _execute_compare_alternatives(_params(), [], None)
        ory = next(r for r in out["comparison"] if r["destination"] == "ORY")
        assert "Same metro area" in ory["notes"][0]

    def test_explicit_empty_lists_search_only_the_base(self, fake_search):
        calls, prices = fake_search
        prices[("GIG", "CDG")] = 5900.0
        out = _execute_compare_alternatives(_params(), [], [])
        assert [(o, d) for o, d, _ in calls] == [("GIG", "CDG")]
        assert out["searched_pairs"] == 1

    def test_explicit_origins_replace_the_suggestions(self, fake_search):
        calls, prices = fake_search
        prices.update({("GIG", "CDG"): 5900.0, ("CNF", "CDG"): 5000.0})
        _execute_compare_alternatives(_params(), ["CNF"], [])
        assert [(o, d) for o, d, _ in calls] == [("GIG", "CDG"), ("CNF", "CDG")]

    def test_base_destination_alternative_is_same_city_only_by_default(self, fake_search):
        calls, _ = fake_search
        _execute_compare_alternatives(_params(), [], None)
        assert [(o, d) for o, d, _ in calls] == [("GIG", "CDG"), ("GIG", "ORY")]

    def test_pairs_are_capped_and_the_skip_is_reported(self, fake_search):
        calls, prices = fake_search
        prices[("GIG", "CDG")] = 5900.0
        out = _execute_compare_alternatives(_params(), ["GRU", "VCP", "CNF", "BSB"], ["ORY", "BRU"])
        assert len(calls) == server.MAX_COMPARE_PAIRS
        assert out["skipped_pairs"] == 15 - server.MAX_COMPARE_PAIRS
        # every origin against the base destination is searched before any combination
        assert [(o, d) for o, d, _ in calls][:5] == [
            ("GIG", "CDG"),
            ("GRU", "CDG"),
            ("VCP", "CDG"),
            ("CNF", "CDG"),
            ("BSB", "CDG"),
        ]

    def test_always_sorts_each_search_by_price(self, fake_search):
        calls, prices = fake_search
        prices[("GIG", "CDG")] = 1.0
        _execute_compare_alternatives(_params(sort_by="DURATION"), [], [])
        assert {sort for *_, sort in calls} == {"CHEAPEST"}

    def test_fastest_is_included_only_when_it_differs(self, fake_search):
        _, prices = fake_search
        prices[("GIG", "CDG")] = 5900.0
        out = _execute_compare_alternatives(_params(), [], [])
        row = out["comparison"][0]
        assert row["cheapest"]["price"] == 5900.0
        assert row["fastest"]["travel_time_minutes"] == 800

    def test_all_pairs_failing_is_an_error(self, fake_search):
        out = _execute_compare_alternatives(_params(), [], [])
        assert out["success"] is False
        assert out["comparison"] == []

    def test_unknown_airport_is_a_validation_error(self, fake_search):
        out = _execute_compare_alternatives(_params(), ["ZZZ9"], [])
        assert out["success"] is False
