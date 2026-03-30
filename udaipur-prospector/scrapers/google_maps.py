from __future__ import annotations

from typing import Any

import requests

from config import GOOGLE_MAPS_API_KEY, LOCALITY_COORDS, LOCALITY_RADIUS_METERS, SERPAPI_KEY
from scrapers import BaseScraper, build_property_stub, detect_property_type, normalize_whitespace


class GoogleMapsScraper(BaseScraper):
    platform_name = "google_hotels"

    def scrape(self, locality: str) -> list[dict[str, Any]]:
        if GOOGLE_MAPS_API_KEY:
            return self.scrape_places_api(locality)
        if SERPAPI_KEY:
            return self.scrape_serpapi(locality)
        self.logger.info("google_hotels skipped for %s because no API key is configured", locality)
        return []

    def scrape_places_api(self, locality: str) -> list[dict[str, Any]]:
        lat, lng = LOCALITY_COORDS[locality]
        response = requests.get(
            "https://maps.googleapis.com/maps/api/place/nearbysearch/json",
            params={
                "location": f"{lat},{lng}",
                "radius": LOCALITY_RADIUS_METERS,
                "keyword": f"{locality} udaipur stay hotel homestay",
                "key": GOOGLE_MAPS_API_KEY,
            },
            timeout=30,
        )
        response.raise_for_status()
        results = []
        for place in response.json().get("results", []):
            record = build_property_stub(self.platform_name, locality)
            record.update(
                {
                    "property_name": normalize_whitespace(place.get("name")),
                    "address": normalize_whitespace(place.get("vicinity")),
                    "latitude": place.get("geometry", {}).get("location", {}).get("lat"),
                    "longitude": place.get("geometry", {}).get("location", {}).get("lng"),
                    "property_type": detect_property_type(place.get("name"), " ".join(place.get("types", []))),
                    "average_rating": place.get("rating"),
                    "total_reviews_all_platforms": place.get("user_ratings_total"),
                    "google_maps_url": f"https://www.google.com/maps/place/?q=place_id:{place['place_id']}",
                    "has_description": False,
                }
            )
            results.append(self.enrich_geo(record))
        return results

    def scrape_serpapi(self, locality: str) -> list[dict[str, Any]]:
        response = requests.get(
            "https://serpapi.com/search.json",
            params={
                "engine": "google_hotels",
                "q": f"{locality}, Udaipur, Rajasthan",
                "api_key": SERPAPI_KEY,
                "gl": "in",
                "hl": "en",
            },
            timeout=30,
        )
        response.raise_for_status()
        data = response.json()
        properties = data.get("properties", []) or data.get("brands", [])
        results = []
        for property_data in properties:
            record = build_property_stub(self.platform_name, locality)
            gps = property_data.get("gps_coordinates") or {}
            record.update(
                {
                    "property_name": normalize_whitespace(property_data.get("name")),
                    "address": normalize_whitespace(property_data.get("address")),
                    "latitude": gps.get("latitude"),
                    "longitude": gps.get("longitude"),
                    "property_type": detect_property_type(property_data.get("type"), property_data.get("name")),
                    "average_rating": property_data.get("overall_rating"),
                    "total_reviews_all_platforms": property_data.get("reviews"),
                    "photo_count": len(property_data.get("images", [])) or None,
                    "has_description": bool(property_data.get("description")),
                    "description_word_count": len((property_data.get("description") or "").split()),
                    "has_amenities_listed": bool(property_data.get("amenities")),
                    "google_maps_url": property_data.get("link"),
                }
            )
            results.append(self.enrich_geo(record))
        return results

    def parse_listings(self, html: str, locality: str, url: str) -> list[dict]:
        return []
