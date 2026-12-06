"""Database layer for the Video Game Sales Dashboard.

Handles SQLite connection, schema creation, view creation, index creation,
and CSV-to-database import with validation.
"""

from __future__ import annotations

from pathlib import Path
from typing import List, Tuple

import pandas as pd
import sqlite3

DB_PATH = Path("data/games.db")

REQUIRED_SOURCE_COLUMNS: List[str] = [
    "Rank",
    "Name",
    "Platform",
    "Year",
    "Genre",
    "Publisher",
    "NA_Sales",
    "EU_Sales",
    "JP_Sales",
    "Other_Sales",
    "Global_Sales",
]

SCHEMA_SQL = """\
CREATE TABLE IF NOT EXISTS games (
    game_id       INTEGER PRIMARY KEY,
    source_rank   INTEGER,
    name          TEXT NOT NULL,
    platform      TEXT NOT NULL,
    release_year  INTEGER,
    genre         TEXT NOT NULL,
    publisher     TEXT,
    na_sales      REAL NOT NULL CHECK (na_sales >= 0),
    eu_sales      REAL NOT NULL CHECK (eu_sales >= 0),
    jp_sales      REAL NOT NULL CHECK (jp_sales >= 0),
    other_sales   REAL NOT NULL CHECK (other_sales >= 0),
    global_sales  REAL NOT NULL CHECK (global_sales >= 0)
);
"""

REGIONAL_SALES_VIEW_SQL = """\
CREATE VIEW IF NOT EXISTS regional_sales AS
SELECT
    game_id,
    name,
    platform,
    release_year,
    genre,
    'North America' AS region,
    na_sales AS sales
FROM games

UNION ALL

SELECT
    game_id,
    name,
    platform,
    release_year,
    genre,
    'Europe' AS region,
    eu_sales AS sales
FROM games

UNION ALL

SELECT
    game_id,
    name,
    platform,
    release_year,
    genre,
    'Japan' AS region,
    jp_sales AS sales
FROM games

UNION ALL

SELECT
    game_id,
    name,
    platform,
    release_year,
    genre,
    'Other' AS region,
    other_sales AS sales
FROM games;
"""

INDEX_SQL = [
    "CREATE INDEX IF NOT EXISTS idx_games_genre ON games(genre);",
    "CREATE INDEX IF NOT EXISTS idx_games_platform ON games(platform);",
    "CREATE INDEX IF NOT EXISTS idx_games_release_year ON games(release_year);",
    "CREATE INDEX IF NOT EXISTS idx_games_platform_genre_year ON games(platform, genre, release_year);",
]

INSERT_SQL = """\
INSERT INTO games (source_rank, name, platform, release_year, genre, publisher,
                   na_sales, eu_sales, jp_sales, other_sales, global_sales)
VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
"""


def get_connection() -> sqlite3.Connection:
    """Return a new SQLite connection with row_factory set."""
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(DB_PATH)
    connection.row_factory = sqlite3.Row
    return connection


def create_schema(connection: sqlite3.Connection) -> None:
    """Create the games table, regional_sales view, and indexes."""
    cursor = connection.cursor()
    cursor.executescript(SCHEMA_SQL)
    cursor.executescript(REGIONAL_SALES_VIEW_SQL)
    for sql in INDEX_SQL:
        cursor.execute(sql)
    connection.commit()


def _validate_csv(csv_path: Path) -> pd.DataFrame:
    """Read the CSV, verify columns, and return a DataFrame."""
    df = pd.read_csv(csv_path)
    missing = [c for c in REQUIRED_SOURCE_COLUMNS if c not in df.columns]
    if missing:
        raise ValueError(f"Missing source columns: {missing}")
    return df


def _clean_row(row: pd.Series) -> Tuple:
    """Convert a single CSV row into a tuple suitable for INSERT.

    Returns None if the row should be excluded (missing essential fields).
    """
    name = str(row["Name"]).strip()
    platform = str(row["Platform"]).strip() if not pd.isna(row["Platform"]) else ""
    genre = str(row["Genre"]).strip()

    # Exclude rows missing essential fields
    if not name or not platform or not genre:
        return None

    # Convert year to int or None
    try:
        year = int(row["Year"])
    except (ValueError, TypeError):
        year = None

    # Convert sales fields to float, reject negatives
    sales_fields = ["NA_Sales", "EU_Sales", "JP_Sales", "Other_Sales", "Global_Sales"]
    sales = []
    for field in sales_fields:
        val = row[field]
        try:
            fval = float(val)
        except (ValueError, TypeError):
            fval = 0.0
        if fval < 0:
            return None
        sales.append(fval)

    publisher = row["Publisher"]
    if pd.isna(publisher):
        publisher = None
    else:
        publisher = str(publisher).strip() or None

    source_rank = row["Rank"]
    try:
        source_rank = int(source_rank)
    except (ValueError, TypeError):
        source_rank = None

    return (
        source_rank,
        name,
        platform,
        year,
        genre,
        publisher,
        *sales,
    )


def import_csv(csv_path: Path, clear_existing: bool = True) -> dict:
    """Import the CSV into the SQLite database.

    Parameters
    ----------
    csv_path : Path
        Path to the source vgsales.csv file.
    clear_existing : bool
        If True, truncate the games table before importing
        to avoid duplicates on re-run.

    Returns
    -------
    dict
        Summary with keys ``total_rows``, ``inserted``, and ``excluded``.
    """
    df = _validate_csv(csv_path)
    total_rows = len(df)

    connection = get_connection()
    try:
        create_schema(connection)

        if clear_existing:
            connection.execute("DELETE FROM games")
            connection.commit()

        rows_to_insert: list = []
        excluded = 0

        for _, row in df.iterrows():
            cleaned = _clean_row(row)
            if cleaned is None:
                excluded += 1
            else:
                rows_to_insert.append(cleaned)

        connection.executemany(INSERT_SQL, rows_to_insert)
        connection.commit()
    finally:
        connection.close()

    return {
        "total_rows": total_rows,
        "inserted": len(rows_to_insert),
        "excluded": excluded,
    }
