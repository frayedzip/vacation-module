from __future__ import annotations

import re

from bs4 import BeautifulSoup

from scrapers import (
    BaseScraper,
    build_property_stub,
    detect_property_type,
    estimate_room_count,
    extract_first_number,
    normalize_whitespace,
    valid_property_name,
)


class AirbnbScraper(BaseScraper):
    platform_name = "airbnb"

    def parse_listings(self, html: str, locality: str, url: str) -> list[dict]:
        soup = BeautifulSoup(html, "lxml")
        results = []
        seen_urls = set()
        for link in soup.select("main a[href*='/rooms/']"):
            href = link.get("href")
            if not href or href in seen_urls:
                continue
            seen_urls.add(href)

            group = link.find_parent(attrs={"role": "group"}) or link.find_parent("div")
            if group is None:
                continue
            text = normalize_whitespace(group.get_text(" ", strip=True))
            if not text:
                continue

            strings = [normalize_whitespace(part) for part in group.stripped_strings]
            strings = [part for part in strings if part]

            name = None
            property_type = None
            review_count = None
            average_rating = None
            for line in strings:
                if "out of 5 average rating" in line:
                    rating_match = re.search(r"(\d+(?:\.\d+)?)", line)
                    if rating_match:
                        average_rating = float(rating_match.group(1))
                    review_count = extract_first_number(line.split(",")[-1] if "," in line else line)
                elif any(token in line.lower() for token in ["stay in", "flat in", "place to stay", "villa in", "room in"]):
                    property_type = detect_property_type(line)
                elif name is None and valid_property_name(line):
                    name = line
            if not valid_property_name(name):
                fallback_candidates = [part for part in strings if valid_property_name(part)]
                name = max(fallback_candidates, key=len) if fallback_candidates else None

            photo_count = len(group.select("img"))
            rooms, verified = estimate_room_count(text, photo_count=photo_count)
            if not valid_property_name(name):
                continue

            record = build_property_stub(self.platform_name, locality)
            record.update(
                {
                    "property_name": name,
                    "address": locality,
                    "property_type": property_type or detect_property_type(text),
                    "estimated_rooms": rooms,
                    "room_count_verified": verified,
                    "total_reviews_all_platforms": review_count,
                    "average_rating": average_rating,
                    "photo_count": photo_count,
                    "has_description": bool(text),
                    "description_word_count": len(text.split()),
                    "has_amenities_listed": "wifi" in text.lower() or "kitchen" in text.lower(),
                    "airbnb_url": f"https://www.airbnb.co.in{href}",
                }
            )
            results.append(record)
        return results
