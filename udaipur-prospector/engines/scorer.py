from __future__ import annotations


def compute_gap_score(property: dict) -> tuple[int, str, list[str]]:
    score = 0
    reasons: list[str] = []

    intl_platforms = ["on_booking_com", "on_airbnb", "on_agoda"]
    domestic_only = (property["on_makemytrip"] or property["on_goibibo"]) and not any(
        property[p] for p in intl_platforms
    )
    if domestic_only:
        score += 3
        reasons.append("Domestic OTAs only — missing Booking.com, Airbnb, Agoda")

    if property["total_platforms"] >= 1 and not property["on_google_hotels"]:
        score += 3
        reasons.append("Not discoverable on Google Hotels/Maps")

    if (
        property["on_airbnb"]
        and property["on_booking_com"]
        and not property["on_agoda"]
        and not property["on_makemytrip"]
        and not property["on_goibibo"]
    ):
        score += 2
        reasons.append("On Airbnb + Booking.com only — missing Agoda and domestic OTAs")

    platforms_present = sum(
        [
            property["on_booking_com"],
            property["on_airbnb"],
            property["on_makemytrip"],
            property["on_goibibo"],
            property["on_agoda"],
            property["on_google_hotels"],
        ]
    )
    if property["on_airbnb"] and platforms_present == 1:
        score += 2
        reasons.append("Single-platform listing — Airbnb only")

    prime_localities = ["Jagdish Chowk", "Pichola", "Fatehsagar"]
    if (
        property["locality"] in prime_localities
        and property["total_reviews_all_platforms"] is not None
        and property["total_reviews_all_platforms"] < 20
    ):
        score += 2
        reasons.append("Prime location with under 20 reviews — poor traction")

    if property["photo_count"] is not None and property["photo_count"] < 8:
        score += 1
        reasons.append("Fewer than 8 photos — listing visually weak")

    if not property["has_description"] or (
        property["description_word_count"] is not None and property["description_word_count"] < 50
    ):
        score += 1
        reasons.append("Missing or very thin property description")

    if platforms_present == 1:
        score += 1
        reasons.append("Single OTA listing regardless of platform")

    if score >= 7:
        tier = "Tier 1 — Hot"
    elif score >= 4:
        tier = "Tier 2 — Warm"
    else:
        tier = "Tier 3 — Watch"

    return score, tier, reasons
