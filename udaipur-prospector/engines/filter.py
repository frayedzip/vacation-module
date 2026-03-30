from __future__ import annotations

from typing import Any, Optional

from config import FILTERS


def _distance_ok(record: dict[str, Any]) -> bool:
    pichola = record.get("distance_from_pichola_km")
    fatehsagar = record.get("distance_from_fatehsagar_km")
    max_distance = FILTERS["max_distance_from_lake_km"]
    distances = [value for value in [pichola, fatehsagar] if value is not None]
    if not distances:
        return True
    return min(distances) <= max_distance


def _property_type_ok(property_type: Optional[str]) -> bool:
    if not property_type:
        return False
    return any(token in property_type.lower() for token in FILTERS["property_types"])


def _rooms_ok(record: dict[str, Any]) -> bool:
    rooms = record.get("estimated_rooms")
    if rooms is None:
        return True
    return FILTERS["min_rooms"] <= rooms <= FILTERS["max_rooms"]


def passes_filters(record: dict[str, Any]) -> tuple[bool, list[str]]:
    reasons = []
    if not _property_type_ok(record.get("property_type")):
        reasons.append("property type not in target segment")
    if not _rooms_ok(record):
        reasons.append("room count outside 2-15 range")
    if not _distance_ok(record):
        reasons.append("more than 2 km from target lakes")
    return (not reasons, reasons)
