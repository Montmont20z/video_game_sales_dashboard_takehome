"""Parameterised SQL query functions for the Video Game Sales Dashboard.

Each function accepts filter parameters and returns either a list of
sqlite3.Row objects or a pandas DataFrame.  All user values are passed
as SQL placeholders (?); no string concatenation is used.
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional, Tuple

import pandas as pd
import sqlite3


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _build_where_conditions(
    filters: Dict[str, Any],
) -> Tuple[str, List[Any]]:
    """Build WHERE clause components and parameter list from a filters dict.

    Accepted keys: ``genre``, ``platform``, ``release_year_start``,
    ``release_year_end``, ``regions``.

    An empty selection for any key means "all values" (no condition added).
    """
    conditions: List[str] = []
    params: List[Any] = []

    if filters.get("genre"):
        placeholders = ",".join(["?"] * len(filters["genre"]))
        conditions.append(f"genre IN ({placeholders})")
        params.extend(filters["genre"])

    if filters.get("platform"):
        placeholders = ",".join(["?"] * len(filters["platform"]))
        conditions.append(f"platform IN ({placeholders})")
        params.extend(filters["platform"])

    if filters.get("release_year_start") is not None:
        conditions.append("release_year >= ?")
        params.append(filters["release_year_start"])

    if filters.get("release_year_end") is not None:
        conditions.append("release_year <= ?")
        params.append(filters["release_year_end"])

    if filters.get("regions"):
        placeholders = ",".join(["?"] * len(filters["regions"]))
        conditions.append(f"region IN ({placeholders})")
        params.extend(filters["regions"])

    where = ""
    if conditions:
        where = "WHERE " + " AND ".join(conditions)

    return where, params


# ---------------------------------------------------------------------------
# Query functions
# ---------------------------------------------------------------------------

def get_sales_summary(connection: sqlite3.Connection, filters: Dict[str, Any]) -> Dict[str, Any]:
    """Return KPI summary: total sales, game count, platform count, top game."""
    where, params = _build_where_conditions(filters)

    summary_sql = f"""\
    SELECT
        SUM(sales) AS total_sales,
        COUNT(DISTINCT game_id) AS game_count,
        COUNT(DISTINCT platform) AS platform_count
    FROM regional_sales
    {where}
    """
    row = connection.execute(summary_sql, params).fetchone()
    total_sales = float(row["total_sales"]) if row["total_sales"] else 0.0
    game_count = int(row["game_count"]) if row["game_count"] else 0
    platform_count = int(row["platform_count"]) if row["platform_count"] else 0

    top_game_sql = f"""\
    SELECT
        name,
        SUM(sales) AS total_sales
    FROM regional_sales
    {where}
    GROUP BY game_id, name
    ORDER BY total_sales DESC
    LIMIT 1
    """
    top_row = connection.execute(top_game_sql, params).fetchone()
    top_game_name = top_row["name"] if top_row else None
    top_game_sales = float(top_row["total_sales"]) if top_row and top_row["total_sales"] else 0.0

    return {
        "total_sales": total_sales,
        "game_count": game_count,
        "platform_count": platform_count,
        "top_game_name": top_game_name,
        "top_game_sales": top_game_sales,
    }


def get_sales_by_genre(connection: sqlite3.Connection, filters: Dict[str, Any]) -> pd.DataFrame:
    """Aggregate total sales by genre."""
    where, params = _build_where_conditions(filters)
    sql = f"""\
    SELECT
        genre,
        SUM(sales) AS total_sales
    FROM regional_sales
    {where}
    GROUP BY genre
    ORDER BY total_sales DESC
    """
    return pd.read_sql_query(sql, connection, params=params)


def get_sales_by_platform(connection: sqlite3.Connection, filters: Dict[str, Any]) -> pd.DataFrame:
    """Aggregate total sales by platform."""
    where, params = _build_where_conditions(filters)
    sql = f"""\
    SELECT
        platform,
        SUM(sales) AS total_sales
    FROM regional_sales
    {where}
    GROUP BY platform
    ORDER BY total_sales DESC
    """
    return pd.read_sql_query(sql, connection, params=params)


def get_sales_by_region(connection: sqlite3.Connection, filters: Dict[str, Any]) -> pd.DataFrame:
    """Aggregate total sales by region."""
    conditions: List[str] = []
    params: List[Any] = []

    if filters.get("genre"):
        placeholders = ",".join(["?"] * len(filters["genre"]))
        conditions.append(f"genre IN ({placeholders})")
        params.extend(filters["genre"])

    if filters.get("platform"):
        placeholders = ",".join(["?"] * len(filters["platform"]))
        conditions.append(f"platform IN ({placeholders})")
        params.extend(filters["platform"])

    if filters.get("release_year_start") is not None:
        conditions.append("release_year >= ?")
        params.append(filters["release_year_start"])

    if filters.get("release_year_end") is not None:
        conditions.append("release_year <= ?")
        params.append(filters["release_year_end"])

    where = ""
    if conditions:
        where = "WHERE " + " AND ".join(conditions)

    sql = f"""\
    SELECT
        region,
        SUM(sales) AS total_sales
    FROM regional_sales
    {where}
    GROUP BY region
    ORDER BY total_sales DESC
    """
    return pd.read_sql_query(sql, connection, params=params)


def get_sales_trend_by_year(connection: sqlite3.Connection, filters: Dict[str, Any]) -> pd.DataFrame:
    """Aggregate total sales by release year."""
    where, params = _build_where_conditions(filters)
    sql = f"""\
    SELECT
        release_year,
        SUM(sales) AS total_sales
    FROM regional_sales
    {where}
      AND release_year IS NOT NULL
    GROUP BY release_year
    ORDER BY release_year
    """
    return pd.read_sql_query(sql, connection, params=params)


def get_popular_games(connection: sqlite3.Connection, filters: Dict[str, Any], limit: int = 10) -> pd.DataFrame:
    """Return the top-N games by total sales in the selected region(s)."""
    where, params = _build_where_conditions(filters)
    sql = f"""\
    SELECT
        name,
        SUM(sales) AS total_sales
    FROM regional_sales
    {where}
    GROUP BY game_id, name
    ORDER BY total_sales DESC
    LIMIT ?
    """
    params.append(limit)
    return pd.read_sql_query(sql, connection, params=params)


def get_best_genre_per_platform_region(connection: sqlite3.Connection, filters: Dict[str, Any]) -> pd.DataFrame:
    """Return the best-selling genre for each platform-region pair."""
    conditions: List[str] = []
    params: List[Any] = []

    if filters.get("platform") and len(filters["platform"]) == 1:
        conditions.append("platform = ?")
        params.append(filters["platform"][0])

    if filters.get("regions") and len(filters["regions"]) == 1:
        conditions.append("region = ?")
        params.append(filters["regions"][0])

    if filters.get("release_year_start") is not None:
        conditions.append("release_year >= ?")
        params.append(filters["release_year_start"])

    if filters.get("release_year_end") is not None:
        conditions.append("release_year <= ?")
        params.append(filters["release_year_end"])

    where = ""
    if conditions:
        where = "WHERE " + " AND ".join(conditions)

    sql = f"""\
    WITH genre_totals AS (
        SELECT
            platform,
            region,
            genre,
            SUM(sales) AS total_sales,
            COUNT(DISTINCT game_id) AS game_count
        FROM regional_sales
        {where}
        GROUP BY platform, region, genre
    ),
    ranked_genres AS (
        SELECT
            *,
            RANK() OVER (
                PARTITION BY platform, region
                ORDER BY total_sales DESC
            ) AS sales_rank
        FROM genre_totals
    )
    SELECT
        platform,
        region,
        genre AS best_genre,
        total_sales,
        game_count
    FROM ranked_genres
    WHERE sales_rank = 1
    ORDER BY platform, region
    """
    return pd.read_sql_query(sql, connection, params=params)


def get_best_combination(connection: sqlite3.Connection, filters: Dict[str, Any], limit: int = 10) -> pd.DataFrame:
    """Return the top-N genre/platform/region combinations by total sales."""
    conditions: List[str] = []
    params: List[Any] = []

    if filters.get("genre"):
        placeholders = ",".join(["?"] * len(filters["genre"]))
        conditions.append(f"genre IN ({placeholders})")
        params.extend(filters["genre"])

    if filters.get("platform"):
        placeholders = ",".join(["?"] * len(filters["platform"]))
        conditions.append(f"platform IN ({placeholders})")
        params.extend(filters["platform"])

    if filters.get("release_year_start") is not None:
        conditions.append("release_year >= ?")
        params.append(filters["release_year_start"])

    if filters.get("release_year_end") is not None:
        conditions.append("release_year <= ?")
        params.append(filters["release_year_end"])

    if filters.get("regions"):
        placeholders = ",".join(["?"] * len(filters["regions"]))
        conditions.append(f"region IN ({placeholders})")
        params.extend(filters["regions"])

    where = ""
    if conditions:
        where = "WHERE " + " AND ".join(conditions)

    sql = f"""\
    SELECT
        genre,
        platform,
        region,
        SUM(sales) AS total_sales,
        COUNT(DISTINCT game_id) AS game_count
    FROM regional_sales
    {where}
    GROUP BY genre, platform, region
    ORDER BY total_sales DESC
    LIMIT ?
    """
    params.append(limit)
    return pd.read_sql_query(sql, connection, params=params)


def get_filter_options(connection: sqlite3.Connection) -> Dict[str, list]:
    """Return distinct values for each filter dropdown."""
    genres = [
        r["genre"]
        for r in connection.execute(
            "SELECT DISTINCT genre FROM games WHERE genre IS NOT NULL ORDER BY genre"
        ).fetchall()
    ]
    platforms = [
        r["platform"]
        for r in connection.execute(
            "SELECT DISTINCT platform FROM games WHERE platform IS NOT NULL ORDER BY platform"
        ).fetchall()
    ]
    regions = ["North America", "Europe", "Japan", "Other"]
    year_range = connection.execute(
        "SELECT MIN(release_year) AS min_year, MAX(release_year) AS max_year FROM games WHERE release_year IS NOT NULL"
    ).fetchone()

    return {
        "genres": genres,
        "platforms": platforms,
        "regions": regions,
        "year_min": int(year_range["min_year"]) if year_range["min_year"] else 1980,
        "year_max": int(year_range["max_year"]) if year_range["max_year"] else 2020,
    }
