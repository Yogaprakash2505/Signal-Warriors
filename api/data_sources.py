from pathlib import Path

DATA_DIR = Path(__file__).resolve().parents[1] / "data"
TOWERS = {
    "tower-1": {
        "name": "Tower 01",
        "file": DATA_DIR / "telecom_kpi.csv",
        "area": "Central district",
    },
    "tower-2": {
        "name": "Tower 02",
        "file": DATA_DIR / "telecom_kpi - Tower2.csv",
        "area": "North district",
    },
    "tower-3": {
        "name": "Tower 03",
        "file": DATA_DIR / "telecom_kpi - Tower3.csv",
        "area": "East district",
    },
    "tower-4": {
        "name": "Tower 04",
        "file": DATA_DIR / "telecom_kpi - Tower4.csv",
        "area": "West district",
    },
}
