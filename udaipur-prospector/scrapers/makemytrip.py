from __future__ import annotations

import json
import re

from bs4 import BeautifulSoup

from scrapers import (
    BaseScraper,
    build_property_stub,
    detect_property_type,
    estimate_room_count,
    extract_first_number,
    normalize_whitespace,
)


class MakeMyTripScraper(BaseScraper):
    platform_name = "makemytrip"

    def parse_listings(self, html: str, locality: str, url: str) -> list[dict]:
        soup = BeautifulSoup(html, "lxml")
        results = []

        for card in soup.select("[id*='ListingRow'], .listingRow, .listingCard"):
            text = normalize_whitespace(card.get_text(" ", strip=True))
            if not text:
                continue
            name_node = card.find(["h2", "h3", "a"])
            name = normalize_whitespace(name_node.get_text(" ", strip=True) if name_node else None)
            photo_count = len(card.select("img"))
            rooms, verified = estimate_room_count(text, photo_count=photo_count)
            record = build_property_stub(self.platform_name, locality)
            record.update(
                {
                    "property_name": name,
                    "address": locality,
                    "property_type": detect_property_type(name, text),
                    "estimated_rooms": rooms,
                    "room_count_verified": verified,
                    "total_reviews_all_platforms": extract_first_number(text),
                    "photo_count": photo_count,
                    "has_description": bool(text),
                    "description_word_count": len(text.split()),
                    "has_amenities_listed": any(token in text.lower() for token in ["wifi", "breakfast", "parking"]),
                }
            )
            results.append(record)

        if results:
            return results

        for script in soup.find_all("script"):
            content = script.string or script.get_text()
            if "__NEXT_DATA__" in content:
                try:
                    payload = json.loads(re.search(r"\{.*\}", content, re.DOTALL).group(0))
                except Exception:
                    continue
                serialized = json.dumps(payload)
                for match in re.finditer(r'"hotelName":"([^"]+)"', serialized):
                    name = match.group(1)
                    record = build_property_stub(self.platform_name, locality)
                    record.update(
                        {
                            "property_name": name,
                            "address": locality,
                            "property_type": detect_property_type(name),
                        }
                    )
                    results.append(record)
                break
        return results
