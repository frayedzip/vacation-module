from __future__ import annotations

from typing import Iterable, Optional, Tuple

from haversine import haversine


Coordinate = Tuple[float, float]


def distance_km(origin: Coordinate, destination: Coordinate) -> float:
    return float(haversine(origin, destination))


def nearest_distance_km(
    point: Optional[Coordinate], candidates: Iterable[Coordinate]
) -> Optional[float]:
    if point is None:
        return None
    distances = [distance_km(point, candidate) for candidate in candidates]
    return min(distances) if distances else None
