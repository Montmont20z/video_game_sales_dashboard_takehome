"""One-time script to import the vgsales CSV into the SQLite database."""

import sys
from pathlib import Path

# Ensure the project root is on sys.path so database module can be imported
project_root = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(project_root))

from database import DB_PATH, import_csv

CSV_PATH = Path("data/raw/vgsales.csv")


def main() -> None:
    if not CSV_PATH.exists():
        print(f"Error: CSV file not found at {CSV_PATH}")
        print("Please download the dataset and place it there.")
        sys.exit(1)

    print(f"Importing {CSV_PATH} into {DB_PATH} ...")
    result = import_csv(CSV_PATH)
    print(f"Done. Total rows: {result['total_rows']}, "
          f"Inserted: {result['inserted']}, "
          f"Excluded: {result['excluded']}")


if __name__ == "__main__":
    main()
