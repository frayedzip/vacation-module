from __future__ import annotations

import math
import re
from collections import defaultdict
from typing import Any

from utils.geo import distance_km


PLATFORM_URL_FIELDS = {
    "booking_com": "booking_url",
    "airbnb": "airbnb_url",
    "google_hotels": "google_maps_url",
}


def rounded_coordinate_key(record: dict[str, Any]) -> tuple[float, float] | None:
    lat = record.get("latitude")
    lng = record.get("longitude")
    if lat is None or lng is None:
        return None
    return round(lat, 4), round(lng, 4)


def name_tokens(name: str | None) -> set[str]:
    if not name:
        return set()
    return {token for token in re.findall(r"[a-z0-9]+", name.lower()) if len(token) > 2}


def likely_same_property(left: dict[str, Any], right: dict[str, Any]) -> bool:
    left_coords = (left.get("latitude"), left.get("longitude"))
    right_coords = (right.get("latitude"), right.get("longitude"))
    if None in left_coords or None in right_coords:
        return False
    if distance_km(left_coords, right_coords) > 0.05:
        return False
    return len(name_tokens(left.get("property_name")) & name_tokens(right.get("property_name"))) >= 2


def merge_records(primary: dict[str, Any], incoming: dict[str, Any]) -> dict[str, Any]:
    merged = dict(primary)

    for flag in [
        "on_booking_com",
        "on_airbnb",
        "on_makemytrip",
        "on_goibibo",
        "on_agoda",
        "on_google_hotels",
    ]:
        merged[flag] = bool(primary.get(flag) or incoming.get(flag))

    merged["total_platforms"] = sum(
        int(merged[flag])
        for flag in [
            "on_booking_com",
            "on_airbnb",
            "on_makemytrip",
            "on_goibibo",
            "on_agoda",
            "on_google_hotels",
        ]
    )

    richer_description = primary if primary.get("description_word_count", 0) >= incoming.get("description_word_count", 0) else incoming
    for field in [
        "property_name",
        "address",
        "property_type",
        "owner_name",
        "contact_phone",
        "contact_email",
        "data_source",
    ]:
        merged[field] = richer_description.get(field) or merged.get(field) or incoming.get(field)

    for field in ["latitude", "longitude", "distance_from_pichola_km", "distance_from_fatehsagar_km", "average_rating"]:
        merged[field] = merged.get(field) if merged.get(field) is not None else incoming.get(field)

    merged["photo_count"] = max(primary.get("photo_count") or 0, incoming.get("photo_count") or 0) or None
    merged["description_word_count"] = max(primary.get("description_word_count") or 0, incoming.get("description_word_count") or 0)
    merged["has_description"] = bool(primary.get("has_description") or incoming.get("has_description"))
    merged["has_amenities_listed"] = bool(primary.get("has_amenities_listed") or incoming.get("has_amenities_listed"))
    merged["total_reviews_all_platforms"] = max(primary.get("total_reviews_all_platforms") or 0, incoming.get("total_reviews_all_platforms") or 0) or None

    left_rooms = primary.get("estimated_rooms")
    right_rooms = incoming.get("estimated_rooms")
    if left_rooms and right_rooms and left_rooms != right_rooms:
        merged["estimated_rooms"] = max(left_rooms, right_rooms)
        merged["room_count_verified"] = False
    else:
        merged["estimated_rooms"] = left_rooms or right_rooms
        merged["room_count_verified"] = bool(primary.get("room_count_verified") and incoming.get("room_count_verified"))

    for platform, field in PLATFORM_URL_FIELDS.items():
        merged[field] = primary.get(field) or incoming.get(field)

    merged["raw_platforms"] = sorted(set((primary.get("raw_platforms") or []) + (incoming.get("raw_platforms") or [])))
    return merged


def deduplicate_properties(records: list[dict[str, Any]]) -> list[dict[str, Any]]:
    grouped: dict[tuple[float, float] | str, list[dict[str, Any]]] = defaultdict(list)
    for record in records:
        grouped[rounded_coordinate_key(record) or f"name:{(record.get('property_name') or '').lower()}"].append(record)

    merged_records: list[dict[str, Any]] = []
    for bucket in grouped.values():
        combined: list[dict[str, Any]] = []
        for record in bucket:
            for index, existing in enumerate(combined):
                if likely_same_property(existing, record):
                    combined[index] = merge_records(existing, record)
                    break
            else:
                combined.append(record)
        merged_records.extend(combined)
    return merged_records
