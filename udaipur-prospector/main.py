from __future__ import annotations

import json
from pathlib import Path

from config import OUTPUT_DIR, TARGET_LOCALITIES
from engines.deduplicator import deduplicate_properties
from engines.exporter import export_outputs
from engines.filter import passes_filters
from engines.scorer import compute_gap_score
from scrapers.agoda import AgodaScraper
from scrapers.airbnb import AirbnbScraper
from scrapers.booking import BookingScraper
from scrapers.goibibo import GoibiboScraper
from scrapers.google_maps import GoogleMapsScraper
from scrapers.makemytrip import MakeMyTripScraper
from utils.logger import setup_logger


LOGGER = setup_logger()


def build_scrapers():
    return [
        BookingScraper(),
        AirbnbScraper(),
        MakeMyTripScraper(),
        GoibiboScraper(),
        AgodaScraper(),
        GoogleMapsScraper(),
    ]


def save_partial(records: list[dict]) -> None:
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    partial_path = OUTPUT_DIR / "partial_results.json"
    partial_path.write_text(json.dumps(records, ensure_ascii=False, indent=2), encoding="utf-8")
    LOGGER.info("Saved partial results to %s", partial_path)


def run_pipeline() -> list[dict]:
    raw_records: list[dict] = []
    filtered_records: list[dict] = []
    try:
        for locality in TARGET_LOCALITIES:
            LOGGER.info("Starting locality: %s", locality)
            for scraper in build_scrapers():
                LOGGER.info("Running scraper %s for %s", scraper.platform_name, locality)
                try:
                    properties = scraper.scrape(locality)
                except Exception as exc:
                    LOGGER.exception("Unhandled scraper failure for %s / %s: %s", scraper.platform_name, locality, exc)
                    continue

                LOGGER.info("%s returned %s properties for %s", scraper.platform_name, len(properties), locality)
                for property_record in properties:
                    raw_records.append(property_record)
                    passed, reasons = passes_filters(property_record)
                    if passed:
                        filtered_records.append(property_record)
                        LOGGER.info("Property kept: %s", property_record.get("property_name"))
                    else:
                        LOGGER.info(
                            "Property filtered out: %s | %s",
                            property_record.get("property_name"),
                            "; ".join(reasons),
                        )
    except KeyboardInterrupt:
        LOGGER.warning("Keyboard interrupt received, saving partial results")
        save_partial(filtered_records or raw_records)
        raise

    deduped = deduplicate_properties(filtered_records)
    for record in deduped:
        score, tier, reasons = compute_gap_score(record)
        record["gap_score"] = score
        record["priority_tier"] = tier
        record["gap_reasons"] = reasons
        record["total_platforms"] = sum(
            int(record[flag])
            for flag in [
                "on_booking_com",
                "on_airbnb",
                "on_makemytrip",
                "on_goibibo",
                "on_agoda",
                "on_google_hotels",
            ]
        )
    export_outputs(deduped)
    LOGGER.info("Pipeline complete with %s final properties", len(deduped))
    return deduped


if __name__ == "__main__":
    run_pipeline()
