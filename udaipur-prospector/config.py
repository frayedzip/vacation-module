from __future__ import annotations

import os
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()

BASE_DIR = Path(__file__).resolve().parent
OUTPUT_DIR = BASE_DIR / "output"
CACHE_DIR = BASE_DIR / "cache"
LOG_FILE = OUTPUT_DIR / "scrape_log.txt"

TARGET_LOCALITIES = [
    "Jagdish Chowk",
    "Pichola",
    "Fatehsagar",
    "Rani Road",
    "Fatehpura",
    "Saheli Nagar",
    "Panchwati",
    "Ambamata",
]

LOCALITY_COORDS = {
    "Jagdish Chowk": (24.5763, 73.6831),
    "Pichola": (24.5752, 73.6809),
    "Fatehsagar": (24.5958, 73.6742),
    "Rani Road": (24.5820, 73.6878),
    "Fatehpura": (24.5680, 73.6910),
    "Saheli Nagar": (24.5890, 73.6820),
    "Panchwati": (24.5710, 73.6870),
    "Ambamata": (24.5840, 73.6760),
}

FILTERS = {
    "property_types": [
        "homestay",
        "bnb",
        "b&b",
        "villa",
        "guest house",
        "boutique hotel",
        "small hotel",
        "heritage home",
    ],
    "min_rooms": 2,
    "max_rooms": 15,
    "max_distance_from_lake_km": 2.0,
    "lake_coords": {
        "pichola": (24.5752, 73.6809),
        "fatehsagar": (24.5958, 73.6742),
    },
}

SCRAPE_DELAY_MIN = 3
SCRAPE_DELAY_MAX = 8
MAX_RETRIES = 3
CACHE_EXPIRY_HOURS = 24
LOCALITY_RADIUS_METERS = 500
DEFAULT_TIMEOUT_MS = 20000

SERPAPI_KEY = os.getenv("SERPAPI_KEY", "")
GOOGLE_MAPS_API_KEY = os.getenv("GOOGLE_MAPS_API_KEY", "")
SCRAPERAPI_KEY = os.getenv("SCRAPERAPI_KEY", "")

PLAYWRIGHT_HEADLESS = os.getenv("PLAYWRIGHT_HEADLESS", "true").lower() == "true"
PLAYWRIGHT_SLOW_MO_MS = int(os.getenv("PLAYWRIGHT_SLOW_MO_MS", "0"))

STATIC_USER_AGENTS = [
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/123.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
]

PLATFORM_SEARCH_TEMPLATES = {
    "booking_com": "https://www.booking.com/searchresults.html?ss={query}",
    "airbnb": "https://www.airbnb.co.in/s/{slug}--Udaipur/homes",
    "makemytrip": "https://www.makemytrip.com/hotels/{slug}-hotels-udaipur.html",
    "goibibo": "https://www.goibibo.com/hotels/hotels-in-{slug}-udaipur/",
    "agoda": "https://www.agoda.com/search?city=Udaipur&area={query}",
}
