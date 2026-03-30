from __future__ import annotations

import re

from bs4 import BeautifulSoup

from scrapers import BaseScraper, build_property_stub, detect_property_type, estimate_room_count, extract_first_number, normalize_whitespace


class AgodaScraper(BaseScraper):
    platform_name = "agoda"

    def parse_listings(self, html: str, locality: str, url: str) -> list[dict]:
        soup = BeautifulSoup(html, "lxml")
        results = []
        for card in soup.select("[data-selenium='hotel-item'], [data-element-name='searchResultPropertyCard'], .PropertyCard"):
            text = normalize_whitespace(card.get_text(" ", strip=True))
            if not text:
                continue
            name_node = card.select_one("[data-selenium='hotel-name'], [data-element-name='property-name']")
            name = normalize_whitespace(name_node.get_text(" ", strip=True) if name_node else None)
            review_node = card.select_one("[data-selenium='review-score'], [data-element-name='review-score']")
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
                    "average_rating": float(re.search(r"(\d+(?:\.\d+)?)", review_node.get_text(" ", strip=True)).group(1)) if review_node and re.search(r"(\d+(?:\.\d+)?)", review_node.get_text(" ", strip=True)) else None,
                    "photo_count": photo_count,
                    "has_description": bool(text),
                    "description_word_count": len(text.split()),
                    "has_amenities_listed": any(token in text.lower() for token in ["wifi", "breakfast", "pool"]),
                }
            )
            results.append(record)
        return results
