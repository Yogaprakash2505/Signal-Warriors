from pathlib import Path

DATA_DIR = Path(__file__).resolve().parents[1] / "data"


def _location(slug: str, name: str, area: str) -> tuple[str, dict]:
    return slug, {"name": name, "file": DATA_DIR / "locations" / f"{slug}.csv", "area": area}


# The live network: one monitored site per location in Updated_KPI_Parameters.
# (The code calls a site a "tower"; its id is the location.)
TOWERS = dict([
    _location("chennai", "Chennai", "India"),
    _location("delhi", "Delhi", "India"),
    _location("kolkata", "Kolkata", "India"),
    _location("mumbai", "Mumbai", "India"),
    _location("berlin", "Berlin", "Germany"),
    _location("new-york", "New York", "United States"),
    _location("san-francisco", "San Francisco", "United States"),
    _location("tokyo", "Tokyo", "Japan"),
])
