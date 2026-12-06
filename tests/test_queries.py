"""Tests for query functions."""

import sqlite3
from pathlib import Path

import pandas as pd
import pytest

from database import create_schema, get_connection
from queries import (
    get_best_combination,
    get_best_genre_per_platform_region,
    get_filter_options,
    get_popular_games,
    get_sales_by_genre,
    get_sales_by_platform,
    get_sales_by_region,
    get_sales_summary,
    get_sales_trend_by_year,
)

TEST_CSV = """\
Rank,Name,Platform,Year,Genre,Publisher,NA_Sales,EU_Sales,JP_Sales,Other_Sales,Global_Sales
1,Game A,Wii,2010,Action,Nintendo,10.0,5.0,2.0,1.0,18.0
2,Game B,Wii,2010,Sports,Nintendo,8.0,4.0,1.0,0.5,13.5
3,Game C,PS2,2008,Racing,EA,6.0,3.0,1.0,0.5,10.5
4,Game D,PS2,2012,Sports,Eidos,5.0,2.0,0.5,0.3,7.8
5,Game E,Xbox,2010,Action,Microsoft,4.0,2.0,0.5,0.2,6.7
"""

TEST_CSV_PATH = Path("tests/test_query_data.csv")


@pytest.fixture(autouse=True)
def write_test_csv():
    TEST_CSV_PATH.write_text(TEST_CSV)
    yield
    TEST_CSV_PATH.unlink(missing_ok=True)


@pytest.fixture
def db_with_data(tmp_path):
    import database
    db_path = tmp_path / "test.db"
    orig = database.DB_PATH
    database.DB_PATH = db_path
    try:
        database.import_csv(TEST_CSV_PATH)
        conn = database.get_connection()
        yield conn
        conn.close()
    finally:
        database.DB_PATH = orig


@pytest.fixture
def empty_db(tmp_path):
    import database
    db_path = tmp_path / "test_empty.db"
    orig = database.DB_PATH
    database.DB_PATH = db_path
    conn = database.get_connection()
    create_schema(conn)
    conn.commit()
    yield conn
    conn.close()
    database.DB_PATH = orig
    database.DB_PATH = orig


class TestSalesSummary:
    def test_total_sales(self, db_with_data):
        summary = get_sales_summary(
            db_with_data,
            {"genre": [], "platform": [], "regions": [],
             "release_year_start": 2000, "release_year_end": 2030},
        )
        assert summary["total_sales"] == pytest.approx(56.5)

    def test_game_count(self, db_with_data):
        summary = get_sales_summary(
            db_with_data,
            {"genre": [], "platform": [], "regions": [],
             "release_year_start": 2000, "release_year_end": 2030},
        )
        assert summary["game_count"] == 5

    def test_filter_by_genre(self, db_with_data):
        summary = get_sales_summary(
            db_with_data,
            {"genre": ["Action"], "platform": [], "regions": [],
             "release_year_start": 2000, "release_year_end": 2030},
        )
        assert summary["total_sales"] == pytest.approx(24.7)

    def test_filter_by_region(self, db_with_data):
        summary = get_sales_summary(
            db_with_data,
            {"genre": [], "platform": [], "regions": ["North America"],
             "release_year_start": 2000, "release_year_end": 2030},
        )
        assert summary["total_sales"] == pytest.approx(33.0)


class TestChartAggregation:
    def test_sales_by_genre(self, db_with_data):
        df = get_sales_by_genre(
            db_with_data,
            {"genre": [], "platform": [], "regions": [],
             "release_year_start": 2000, "release_year_end": 2030},
        )
        assert len(df) == 3
        action_total = df[df["genre"] == "Action"]["total_sales"].iloc[0]
        assert action_total == pytest.approx(24.7)

    def test_sales_by_platform(self, db_with_data):
        df = get_sales_by_platform(
            db_with_data,
            {"genre": [], "platform": [], "regions": [],
             "release_year_start": 2000, "release_year_end": 2030},
        )
        assert len(df) == 3

    def test_sales_by_region(self, db_with_data):
        df = get_sales_by_region(
            db_with_data,
            {"genre": [], "platform": [],
             "release_year_start": 2000, "release_year_end": 2030},
        )
        assert len(df) == 4
        na_total = df[df["region"] == "North America"]["total_sales"].iloc[0]
        assert na_total == pytest.approx(33.0)

    def test_sales_trend_by_year(self, db_with_data):
        df = get_sales_trend_by_year(
            db_with_data,
            {"genre": [], "platform": [], "regions": [],
             "release_year_start": 2000, "release_year_end": 2030},
        )
        assert len(df) == 3


class TestPopularGames:
    def test_ranking(self, db_with_data):
        df = get_popular_games(
            db_with_data,
            {"genre": [], "platform": [], "regions": [],
             "release_year_start": 2000, "release_year_end": 2030},
        )
        assert df.iloc[0]["name"] == "Game A"

    def test_filter_by_region(self, db_with_data):
        df = get_popular_games(
            db_with_data,
            {"genre": [], "platform": [], "regions": ["North America"],
             "release_year_start": 2000, "release_year_end": 2030},
        )
        assert df.iloc[0]["name"] == "Game A"

        assert df.iloc[0]["name"] == "Game A"


class TestRecommendations:
    def test_best_genre_per_platform_region(self, db_with_data):
        df = get_best_genre_per_platform_region(
            db_with_data,
            {"genre": [], "platform": [], "regions": [],
             "release_year_start": 2000, "release_year_end": 2030},
        )
        assert "best_genre" in df.columns
        assert len(df) > 0

    def test_best_combination(self, db_with_data):
        df = get_best_combination(
            db_with_data,
            {"genre": [], "platform": [], "regions": [],
             "release_year_start": 2000, "release_year_end": 2030},
        )
        assert len(df) == 10
        assert df.iloc[0]["total_sales"] == pytest.approx(10.0)
        assert df.iloc[0]["genre"] == "Action"
        assert df.iloc[0]["platform"] == "Wii"
        assert df.iloc[0]["region"] == "North America"


class TestFilterOptions:
    def test_returns_all_keys(self, db_with_data):
        opts = get_filter_options(db_with_data)
        assert set(opts.keys()) == {"genres", "platforms", "regions",
                                     "year_min", "year_max"}

    def test_genres_list(self, db_with_data):
        opts = get_filter_options(db_with_data)
        assert set(opts["genres"]) == {"Action", "Sports", "Racing"}

