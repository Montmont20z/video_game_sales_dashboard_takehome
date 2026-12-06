"""Tests for database schema, view, and CSV import."""

import sqlite3
from pathlib import Path

import pandas as pd
import pytest

from database import (
    DB_PATH,
    _clean_row,
    create_schema,
    get_connection,
    import_csv,
)

TEST_CSV = """\
Rank,Name,Platform,Year,Genre,Publisher,NA_Sales,EU_Sales,JP_Sales,Other_Sales,Global_Sales
1,Test Game A,Wii,2010,Action,Nintendo,10.0,5.0,2.0,1.0,18.0
2,Test Game B,PS2,2008,Racing,EA,8.0,4.0,1.0,0.5,13.5
3,Test Game C,Xbox,2012,Sports,Microsoft,6.0,3.0,0.5,0.3,9.8
4,Missing Platform,,2010,Action,Pub,1.0,1.0,0.5,0.2,2.7
5,Test Game D,Wii,,Sports,Nintendo,3.0,2.0,1.0,0.5,6.5
"""

GOOD_CSV = Path("tests/test_data_good.csv")
BAD_CSV = Path("tests/test_data_bad.csv")


@pytest.fixture(autouse=True)
def write_test_csvs():
    GOOD_CSV.write_text(TEST_CSV)
    BAD_CSV.write_text("Rank,Name,Platform\n1,Test,Wii\n")
    yield
    GOOD_CSV.unlink(missing_ok=True)
    BAD_CSV.unlink(missing_ok=True)


@pytest.fixture
def temp_db(tmp_path):
    from database import DB_PATH as orig_db
    import database
    original = database.DB_PATH
    database.DB_PATH = tmp_path / "test_games.db"
    conn = database.get_connection()
    create_schema(conn)
    yield conn
    database.DB_PATH = original
    conn.close()


class TestSchema:
    def test_games_table_columns(self, temp_db):
        cursor = temp_db.execute("PRAGMA table_info(games)")
        columns = {row["name"] for row in cursor.fetchall()}
        expected = {
            "game_id", "source_rank", "name", "platform",
            "release_year", "genre", "publisher",
            "na_sales", "eu_sales", "jp_sales",
            "other_sales", "global_sales",
        }
        assert expected.issubset(columns)

    def test_games_primary_key(self, temp_db):
        cursor = temp_db.execute("PRAGMA table_info(games)")
        pk_columns = [
            row["name"] for row in cursor.fetchall() if row["pk"]
        ]
        assert "game_id" in pk_columns


class TestView:
    def test_regional_sales_view_exists(self, temp_db):
        cursor = temp_db.execute(
            "SELECT name FROM sqlite_master WHERE type='view'"
        )
        views = {row["name"] for row in cursor.fetchall()}
        assert "regional_sales" in views

    def test_four_rows_per_game(self, temp_db):
        create_schema(temp_db)
        temp_db.execute(
            "INSERT INTO games (name, platform, genre, na_sales, eu_sales, "
            "jp_sales, other_sales, global_sales) "
            "VALUES ('A', 'Wii', 'Action', 1.0, 2.0, 3.0, 4.0, 10.0)"
        )
        temp_db.commit()
        rows = temp_db.execute(
            "SELECT * FROM regional_sales WHERE name='A'"
        ).fetchall()
        assert len(rows) == 4

    def test_regional_mapping(self, temp_db):
        create_schema(temp_db)
        temp_db.execute(
            "INSERT INTO games (name, platform, genre, na_sales, eu_sales, "
            "jp_sales, other_sales, global_sales) "
            "VALUES ('A', 'Wii', 'Action', 1.5, 2.5, 3.5, 4.5, 12.0)"
        )
        temp_db.commit()
        rows = {
            row["region"]: row["sales"]
            for row in temp_db.execute(
                "SELECT region, sales FROM regional_sales WHERE name='A'"
            ).fetchall()
        }
        assert rows["North America"] == 1.5
        assert rows["Europe"] == 2.5
        assert rows["Japan"] == 3.5
        assert rows["Other"] == 4.5

    def test_no_global_double_counting(self, temp_db):
        create_schema(temp_db)
        temp_db.execute(
            "INSERT INTO games (name, platform, genre, na_sales, eu_sales, "
            "jp_sales, other_sales, global_sales) "
            "VALUES ('A', 'Wii', 'Action', 1.0, 2.0, 3.0, 4.0, 10.0)"
        )
        temp_db.commit()
        regions = [
            row["region"]
            for row in temp_db.execute(
                "SELECT region FROM regional_sales WHERE name='A'"
            ).fetchall()
        ]
        assert "Global" not in regions


class TestImport:
    def test_import_success(self, tmp_path):
        db_path = tmp_path / "test.db"
        import database
        orig = database.DB_PATH
        database.DB_PATH = db_path
        try:
            result = import_csv(GOOD_CSV)
            assert result["inserted"] == 4
            assert result["excluded"] == 1
            conn = database.get_connection()
            count = conn.execute("SELECT COUNT(*) FROM games").fetchone()[0]
            conn.close()
            assert count == 4
        finally:
            database.DB_PATH = orig

    def test_import_missing_columns(self, tmp_path):
        import database
        orig = database.DB_PATH
        database.DB_PATH = tmp_path / "test.db"
        try:
            with pytest.raises(ValueError, match="Missing source columns"):
                import_csv(BAD_CSV)
        finally:
            database.DB_PATH = orig

    def test_null_year_preserved(self, tmp_path):
        db_path = tmp_path / "test.db"
        import database
        orig = database.DB_PATH
        database.DB_PATH = db_path
        try:
            import_csv(GOOD_CSV)
            conn = database.get_connection()
            row = conn.execute(
                "SELECT release_year FROM games WHERE name='Test Game D'"
            ).fetchone()
            conn.close()
            assert row["release_year"] is None
        finally:
            database.DB_PATH = orig
