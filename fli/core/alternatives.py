"""Alternative airports to try when a route is too expensive.

Two kinds of alternative, both worth a search because fares differ a lot by
departure/arrival airport:

* ``SAME_CITY`` — another airport of the same metro area (GIG/SDU, CDG/ORY).
* ``NEARBY`` — an airport in a nearby city that is reached with a separate
  trip (a short domestic flight, a train). The traveller must add that leg's
  price and time; Google's fare for the main flight does not include it.

The data is a small hand-maintained table, not a geographic query, so it only
suggests places a traveller would plausibly consider.
"""

from __future__ import annotations

from dataclasses import dataclass

SAME_CITY = "SAME_CITY"
NEARBY = "NEARBY"

SAME_CITY_NOTE = "Same metro area: no trip to another city, but check how to get to this airport."
# For an airport the table does not know (e.g. one the traveller named).
DIFFERENT_AIRPORT_NOTE = (
    "Different airport: the fare covers only the main flight; getting to it "
    "(or from it) costs extra time and money."
)

# Airports of one metro area. First entry is the main international airport.
_CITIES: dict[str, tuple[str, ...]] = {
    "Rio de Janeiro": ("GIG", "SDU"),
    "São Paulo": ("GRU", "CGH"),
    "Belo Horizonte": ("CNF", "PLU"),
    "Paris": ("CDG", "ORY"),
    "London": ("LHR", "LGW", "STN", "LTN", "LCY"),
    "New York": ("JFK", "EWR", "LGA"),
    "Milan": ("MXP", "LIN", "BGY"),
    "Rome": ("FCO", "CIA"),
    "Buenos Aires": ("EZE", "AEP"),
    "Washington/Baltimore": ("IAD", "DCA", "BWI"),
    "Chicago": ("ORD", "MDW"),
    "South Florida": ("MIA", "FLL"),
    "Tokyo": ("NRT", "HND"),
    "Istanbul": ("IST", "SAW"),
}

# Domestic/regional-only airports: never worth suggesting for an international trip.
_DOMESTIC_ONLY = frozenset({"SDU", "CGH", "PLU"})

# Cities whose airports are realistic alternatives to each other, reached by a
# separate trip. Entries are international airports only (see _DOMESTIC_ONLY).
_NEARBY_REGIONS: tuple[tuple[str, tuple[str, ...], str], ...] = (
    (
        "Southeast Brazil",
        ("GIG", "GRU", "VCP", "CNF"),
        "Reached by a separate domestic flight or bus: add that ticket's price and time, "
        "and mind baggage and connection risk (two unrelated tickets).",
    ),
    (
        "Paris by high-speed train",
        ("CDG", "BRU", "AMS", "LHR"),
        "Reached by a separate high-speed train to Paris: add that ticket's price and time.",
    ),
)


@dataclass(frozen=True)
class AlternativeAirport:
    """One suggested alternative to an airport."""

    code: str
    relation: str  # SAME_CITY or NEARBY
    note: str


def _city_of(code: str) -> tuple[str, ...]:
    """All airports of ``code``'s metro area, or just ``code`` if it has no siblings."""
    for airports in _CITIES.values():
        if code in airports:
            return airports
    return (code,)


def alternatives_for(code: str) -> list[AlternativeAirport]:
    """Suggest airports to search instead of (or besides) ``code``.

    Same-city airports come first, then nearby cities. ``code`` itself, and
    domestic-only airports, are never suggested.
    """
    code = code.upper()
    siblings = _city_of(code)
    found: dict[str, AlternativeAirport] = {}

    for sibling in siblings:
        if sibling != code and sibling not in _DOMESTIC_ONLY:
            found[sibling] = AlternativeAirport(sibling, SAME_CITY, SAME_CITY_NOTE)

    for _name, region, note in _NEARBY_REGIONS:
        if not set(siblings) & set(region):
            continue
        for other in region:
            if other not in siblings and other not in found:
                found[other] = AlternativeAirport(other, NEARBY, note)

    return list(found.values())
