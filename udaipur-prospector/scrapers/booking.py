from __future__ import annotations

from bs4 import BeautifulSoup

from scrapers import (
    BaseScraper,
    build_property_stub,
    detect_property_type,
    estimate_room_count,
    extract_first_number,
    normalize_whitespace,
)


class BookingScraper(BaseScraper):
    platform_name = "booking_com"

    def parse_listings(self, html: str, locality: str, url: str) -> list[dict]:
        soup = BeautifulSoup(html, "lxml")
        cards = soup.select('[data-testid="property-card"]')
        results = []
        for card in cards:
            record = build_property_stub(self.platform_name, locality)
            title = normalize_whitespace(card.select_one('[data-testid="title"]') and card.select_one('[data-testid="title"]').get_text(" ", strip=True))
            address = normalize_whitespace(card.select_one('[data-testid="address"]') and card.select_one('[data-testid="address"]').get_text(" ", strip=True))
            review_block = normalize_whitespace(card.select_one('[data-testid="review-score"]') and card.select_one('[data-testid="review-score"]').get_text(" ", strip=True))
            review_count = normalize_whitespace(card.select_one('[data-testid="review-score"] + div') and card.select_one('[data-testid="review-score"] + div').get_text(" ", strip=True))
            description = normalize_whitespace(card.get_text(" ", strip=True))
            photo_nodes = card.select("img")
            rooms, verified = estimate_room_count(title, description, photo_count=len(photo_nodes))
            record.update(
                {
                    "property_name": title,
                    "address": address,
                    "property_type": detect_property_type(title, description),
                    "estimated_rooms": rooms,
                    "room_count_verified": verified,
                    "total_reviews_all_platforms": extract_first_number(review_count or review_block),
                    "average_rating": float(review_block.split()[0]) if review_block and review_block.split()[0].replace(".", "", 1).isdigit() else None,
                    "photo_count": len(photo_nodes),
                    "has_description": bool(description),
                    "description_word_count": len(description.split()) if description else 0,
                    "has_amenities_listed": "wifi" in description.lower() if description else False,
                    "booking_url": card.select_one('a[data-testid="title-link"]')["href"] if card.select_one('a[data-testid="title-link"]') else url,
                }
            )
            results.append(record)
        return results
