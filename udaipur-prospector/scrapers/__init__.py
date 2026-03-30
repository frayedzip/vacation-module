from __future__ import annotations

import json
import random
import re
import time
from datetime import datetime, timezone
from typing import Any, Iterable, Optional
from urllib.parse import quote_plus, urlparse
from urllib.robotparser import RobotFileParser

import requests
from bs4 import BeautifulSoup
from fake_useragent import UserAgent
from playwright.sync_api import TimeoutError as PlaywrightTimeoutError
from playwright.sync_api import sync_playwright

from config import (
    DEFAULT_TIMEOUT_MS,
    FILTERS,
    GOOGLE_MAPS_API_KEY,
    LOCALITY_COORDS,
    MAX_RETRIES,
    PLAYWRIGHT_HEADLESS,
    PLAYWRIGHT_SLOW_MO_MS,
    PLATFORM_SEARCH_TEMPLATES,
    SCRAPE_DELAY_MAX,
    SCRAPE_DELAY_MIN,
    SERPAPI_KEY,
    STATIC_USER_AGENTS,
)
from utils.cache import CacheStore
from utils.geo import distance_km
from utils.logger import setup_logger


LOGGER = setup_logger()
_GEOCODE_CACHE: dict[str, Optional[tuple[float, float]]] = {}
_NOMINATIM_DISABLED = False


def generate_user_agent() -> str:
    try:
        return UserAgent().random
    except Exception:
        return random.choice(STATIC_USER_AGENTS)


def slugify_locality(locality: str) -> str:
    return locality.lower().replace(" ", "-")


def build_search_url(platform: str, locality: str) -> str:
    template = PLATFORM_SEARCH_TEMPLATES[platform]
    return template.format(query=quote_plus(f"{locality} Udaipur"), slug=slugify_locality(locality))


def parse_price_to_number(raw_value: Optional[str]) -> Optional[int]:
    if not raw_value:
        return None
    digits = re.sub(r"[^\d]", "", raw_value)
    return int(digits) if digits else None


def extract_first_number(raw_value: Optional[str]) -> Optional[int]:
    if not raw_value:
        return None
    match = re.search(r"(\d+)", raw_value)
    return int(match.group(1)) if match else None


def normalize_whitespace(value: Optional[str]) -> Optional[str]:
    if not value:
        return None
    return re.sub(r"\s+", " ", value).strip()


def valid_property_name(value: Optional[str]) -> bool:
    if not value:
        return False
    normalized = value.strip().lower()
    banned_tokens = [
        "reviews",
        "rating",
        "years hosting",
        "guest favourite",
        "top guest favourite",
        "superhost",
        "show price breakdown",
        "new place to stay",
    ]
    if any(token in normalized for token in banned_tokens):
        return False
    if len(normalized.split()) < 2:
        return False
    if re.fullmatch(r"[\d\s.,₹$€£-]+", normalized):
        return False
    return True


def estimate_room_count(*values: Optional[str], photo_count: Optional[int] = None) -> tuple[Optional[int], bool]:
    for value in values:
        if not value:
            continue
        match = re.search(r"(\d+)\s+(?:bedrooms?|rooms?)", value.lower())
        if match:
            return int(match.group(1)), True
    if photo_count is not None and 4 <= photo_count <= 30:
        return max(2, min(15, round(photo_count / 2))), False
    return None, False


def detect_property_type(*values: Optional[str]) -> Optional[str]:
    haystack = " ".join(filter(None, values)).lower()
    for property_type in FILTERS["property_types"]:
        if property_type in haystack:
            return property_type
    if "hotel" in haystack:
        return "small hotel"
    if "apartment" in haystack:
        return "bnb"
    return None


def coordinates_for_locality(locality: str) -> tuple[float, float]:
    return LOCALITY_COORDS[locality]


def build_property_stub(platform: str, locality: str) -> dict[str, Any]:
    platform_flags = {
        "on_booking_com": False,
        "on_airbnb": False,
        "on_makemytrip": False,
        "on_goibibo": False,
        "on_agoda": False,
        "on_google_hotels": False,
    }
    platform_flags[f"on_{platform}"] = True
    now = datetime.now(timezone.utc).isoformat()
    return {
        "property_name": None,
        "locality": locality,
        "address": None,
        "latitude": None,
        "longitude": None,
        "distance_from_pichola_km": None,
        "distance_from_fatehsagar_km": None,
        "property_type": None,
        "estimated_rooms": None,
        "room_count_verified": False,
        **platform_flags,
        "total_platforms": 1,
        "total_reviews_all_platforms": None,
        "average_rating": None,
        "photo_count": None,
        "has_description": False,
        "description_word_count": 0,
        "has_amenities_listed": False,
        "owner_name": None,
        "contact_phone": None,
        "contact_email": None,
        "google_maps_url": None,
        "airbnb_url": None,
        "booking_url": None,
        "gap_score": 0,
        "priority_tier": "Tier 3 — Watch",
        "gap_reasons": [],
        "data_source": platform,
        "scraped_at": now,
        "raw_platforms": [platform],
    }


def geocode_with_nominatim(query: str, user_agent: str) -> Optional[tuple[float, float]]:
    global _NOMINATIM_DISABLED
    if _NOMINATIM_DISABLED:
        return None
    url = "https://nominatim.openstreetmap.org/search"
    response = requests.get(
        url,
        params={"q": query, "format": "jsonv2", "limit": 1},
        headers={"User-Agent": user_agent},
        timeout=30,
    )
    if response.status_code == 429:
        _NOMINATIM_DISABLED = True
        raise requests.HTTPError("429 Client Error: Too many requests for Nominatim", response=response)
    response.raise_for_status()
    payload = response.json()
    if not payload:
        return None
    return float(payload[0]["lat"]), float(payload[0]["lon"])


def geocode_property(name: Optional[str], locality: str, address: Optional[str], user_agent: str) -> Optional[tuple[float, float]]:
    query = ", ".join(filter(None, [name, address, locality, "Udaipur", "Rajasthan", "India"]))
    if not query:
        return None
    if query in _GEOCODE_CACHE:
        return _GEOCODE_CACHE[query]
    try:
        coords = geocode_with_nominatim(query, user_agent)
        _GEOCODE_CACHE[query] = coords
        return coords
    except Exception as exc:
        if _NOMINATIM_DISABLED:
            LOGGER.warning("Nominatim disabled after rate limiting; skipping geocoding for %s", query)
        else:
            LOGGER.warning("Nominatim geocoding failed for %s: %s", query, exc)
    if GOOGLE_MAPS_API_KEY:
        url = "https://maps.googleapis.com/maps/api/geocode/json"
        try:
            response = requests.get(url, params={"address": query, "key": GOOGLE_MAPS_API_KEY}, timeout=30)
            response.raise_for_status()
            results = response.json().get("results", [])
            if results:
                location = results[0]["geometry"]["location"]
                coords = float(location["lat"]), float(location["lng"])
                _GEOCODE_CACHE[query] = coords
                return coords
        except Exception as exc:
            LOGGER.warning("Google geocoding failed for %s: %s", query, exc)
    _GEOCODE_CACHE[query] = None
    return None


class BaseScraper:
    platform_name = ""

    def __init__(self, cache: Optional[CacheStore] = None, logger=None):
        self.cache = cache or CacheStore()
        self.logger = logger or LOGGER
        self.user_agent = generate_user_agent()

    def build_url(self, locality: str) -> str:
        return build_search_url(self.platform_name, locality)

    def robots_allowed(self, url: str) -> bool:
        parsed = urlparse(url)
        robots_url = f"{parsed.scheme}://{parsed.netloc}/robots.txt"
        parser = RobotFileParser()
        try:
            self.logger.info("%s checking robots.txt %s", self.platform_name, robots_url)
            response = requests.get(
                robots_url,
                headers={"User-Agent": self.user_agent},
                timeout=10,
            )
            response.raise_for_status()
            parser.parse(response.text.splitlines())
            return parser.can_fetch(self.user_agent, url)
        except Exception as exc:
            self.logger.warning("%s robots.txt check failed for %s: %s", self.platform_name, robots_url, exc)
            return True

    def enrich_geo(self, record: dict[str, Any]) -> dict[str, Any]:
        if record.get("latitude") is None or record.get("longitude") is None:
            coords = geocode_property(
                name=record.get("property_name"),
                locality=record["locality"],
                address=record.get("address"),
                user_agent=self.user_agent,
            )
            if coords:
                record["latitude"], record["longitude"] = coords
        if record.get("latitude") is not None and record.get("longitude") is not None:
            point = (record["latitude"], record["longitude"])
            record["distance_from_pichola_km"] = distance_km(point, FILTERS["lake_coords"]["pichola"])
            record["distance_from_fatehsagar_km"] = distance_km(point, FILTERS["lake_coords"]["fatehsagar"])
        return record

    def random_delay(self) -> None:
        time.sleep(random.uniform(SCRAPE_DELAY_MIN, SCRAPE_DELAY_MAX))

    def scrape(self, locality: str) -> list[dict[str, Any]]:
        url = self.build_url(locality)
        if not self.robots_allowed(url):
            self.logger.warning("%s blocked by robots.txt for %s", self.platform_name, url)
            return []

        attempts = 0
        while attempts < MAX_RETRIES:
            attempts += 1
            try:
                return self._scrape_once(locality, url)
            except Exception as exc:
                self.logger.exception(
                    "%s scrape attempt %s failed for %s: %s",
                    self.platform_name,
                    attempts,
                    locality,
                    exc,
                )
        self.logger.error("%s failed 3 consecutive times for %s", self.platform_name, locality)
        return []

    def _scrape_once(self, locality: str, url: str) -> list[dict[str, Any]]:
        cached = self.cache.get(f"{self.platform_name}:{locality}:{url}")
        if cached:
            html = cached["html"]
        else:
            html = self.fetch_html(url)
            self.cache.set(
                f"{self.platform_name}:{locality}:{url}",
                {"url": url, "platform": self.platform_name, "locality": locality, "html": html},
            )
        records = self.parse_listings(html, locality, url)
        cleaned_records = []
        for record in records:
            if not valid_property_name(record.get("property_name")):
                self.logger.info(
                    "%s dropped malformed record before geocoding: %s",
                    self.platform_name,
                    record.get("property_name"),
                )
                continue
            cleaned_records.append(self.enrich_geo(record))
        return cleaned_records

    def fetch_html(self, url: str) -> str:
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch(
                headless=PLAYWRIGHT_HEADLESS,
                slow_mo=PLAYWRIGHT_SLOW_MO_MS,
            )
            context = browser.new_context(user_agent=self.user_agent, locale="en-IN")
            page = context.new_page()
            page.set_default_timeout(DEFAULT_TIMEOUT_MS)
            page.set_default_navigation_timeout(DEFAULT_TIMEOUT_MS)
            self.logger.info("%s visiting %s with UA %s", self.platform_name, url, self.user_agent)
            try:
                page.goto(url, wait_until="domcontentloaded", timeout=DEFAULT_TIMEOUT_MS)
                page.wait_for_timeout(3500)
                self.random_delay()
                html = page.content()
                self.logger.info("%s fetched %s bytes from %s", self.platform_name, len(html), url)
                return html
            except PlaywrightTimeoutError as exc:
                self.logger.warning("%s timed out loading %s after %sms", self.platform_name, url, DEFAULT_TIMEOUT_MS)
                try:
                    html = page.content()
                    self.logger.info("%s recovered partial HTML (%s bytes) after timeout for %s", self.platform_name, len(html), url)
                    return html
                except Exception:
                    raise exc
            finally:
                context.close()
                browser.close()

    def parse_listings(self, html: str, locality: str, url: str) -> list[dict[str, Any]]:
        raise NotImplementedError

    @staticmethod
    def json_ld_blocks(soup: BeautifulSoup) -> Iterable[dict[str, Any]]:
        for script in soup.find_all("script", type="application/ld+json"):
            try:
                payload = json.loads(script.get_text(strip=True))
            except Exception:
                continue
            if isinstance(payload, list):
                for item in payload:
                    if isinstance(item, dict):
                        yield item
            elif isinstance(payload, dict):
                yield payload
