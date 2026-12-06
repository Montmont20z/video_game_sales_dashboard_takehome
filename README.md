# Video Game Sales Analytics Dashboard

An interactive dashboard for analysing historical video game sales by genre, platform, year, and region. The application uses Python, SQLite, Streamlit, and Plotly.

> **Project status:** Implementation complete. All database, query, and dashboard modules are built and tested.

## 1. Objectives

The dashboard is designed to:

- Explore sales performance using filters for **Genre**, **Platform**, **Year**, and **Region**.
- Summarise sales through KPI cards and interactive charts.
- Identify popular games within the selected filters. (filters include Genre, Platform, Year, Region and rank them base on sales)
- Recommend the historically best-performing genre for each platform and region. (aggregate the genre sales, then rank base on genre, able to filter by platform or region)
- Identify the historically best-performing genre/platform/region combination.

The recommendations are **descriptive, data-driven rankings**, not predictions of future sales.

## 2. Technology Stack

| Technology | Responsibility |
|---|---|
| Python 3.10+ | Application logic and database access |
| SQLite | Persistent storage and SQL aggregation |
| Python `sqlite3` | Built-in SQLite driver; no separate database server required |
| Streamlit | Web dashboard, filters, KPI cards, and page layout |
| Pandas | CSV import and conversion of SQL query results into DataFrames |
| Plotly | Interactive charts |
| pytest | Tests for database setup and query results |

### Why SQLite and Streamlit?

The dataset contains only a relatively small number of game records, and the assessment is primarily a filtering and aggregation problem. SQLite supports the required `WHERE`, `GROUP BY`, `SUM`, sorting, and window-function queries without a separate database service. Streamlit provides the web interface directly in Python.

A React frontend, FastAPI server, ORM, or multi-service architecture would add setup and maintenance work without being necessary for this assessment. The SQL query functions will be kept separate from the Streamlit page code so they can be reused by another interface later.

## 3. System Architecture

```mermaid
flowchart TD
    CSV["Kaggle vgsales.csv"] --> IMPORT["CSV import and validation"]
    IMPORT --> DB["SQLite: games table"]
    DB --> VIEW["regional_sales view"]

    UI["Streamlit dashboard"] --> FILTERS["Selected filters"]
    FILTERS --> QUERIES["Python query functions"]
    DB --> QUERIES
    VIEW --> QUERIES
    QUERIES --> RESULTS["SQL result sets / Pandas DataFrames"]
    RESULTS --> UI
    UI --> CHARTS["KPI cards, Plotly charts, tables"]
```

The application has three main parts:

1. **Database layer (`database.py`)** — creates the SQLite database, imports and validates the CSV, creates the table and view, and opens database connections.
2. **Query layer (`queries.py`)** — contains parameterised SQL queries for summaries, charts, popular games, and recommendations.
3. **Presentation layer (`app.py`)** — collects filter selections, calls query functions, and displays the results.

The dashboard queries SQLite directly through Python's `sqlite3` module. There is no REST API between Streamlit and SQLite.

## 4. Database Design

### 4.1 Design overview

Use **one physical table and one virtual view**:

- `games` is the only physical data table. It stores one row for each source dataset record, including the four regional sales columns and `global_sales`.
- `regional_sales` is a SQLite **VIEW**, not a second stored table. It converts the four regional sales columns into rows with a `region` and `sales` value.

This is sufficient for all requirements. The queries do not need relational `JOIN` operations because the analysis can be performed from the `games` table or the `regional_sales` view.

```text
                    SQLite database: games.db

    +----------------------------------------------------+
    |                    games table                     |
    |----------------------------------------------------|
    | game_id (PK)                                       |
    | source_rank, name, platform, release_year          |
    | genre, publisher                                   |
    | na_sales, eu_sales, jp_sales, other_sales          |
    | global_sales                                       |
    +----------------------------------------------------+
                           |
                           | SQLite VIEW (UNION ALL)
                           v
    +----------------------------------------------------+
    |                regional_sales view                 |
    |----------------------------------------------------|
    | game_id, name, platform, release_year, genre       |
    | region, sales                                      |
    +----------------------------------------------------+
```

### 4.2 Physical table: `games`

The table retains the source dataset's game-level structure. `game_id` is an internal primary key generated during import. `source_rank` preserves the dataset's original `Rank` value; it is not used as the primary key.

| Column | SQLite type | Null? | Description |
|---|---|---:|---|
| `game_id` | `INTEGER` | No | Internal primary key (`INTEGER PRIMARY KEY`) |
| `source_rank` | `INTEGER` | Yes | Original dataset `Rank` value |
| `name` | `TEXT` | No | Game title |
| `platform` | `TEXT` | No | Platform, such as PS2 or DS |
| `release_year` | `INTEGER` | Yes | Release year; nullable when the source year is missing or invalid |
| `genre` | `TEXT` | No | Game genre |
| `publisher` | `TEXT` | Yes | Publisher; nullable when unavailable |
| `na_sales` | `REAL` | No | North America sales, in millions of units |
| `eu_sales` | `REAL` | No | Europe sales, in millions of units |
| `jp_sales` | `REAL` | No | Japan sales, in millions of units |
| `other_sales` | `REAL` | No | Other-region sales, in millions of units |
| `global_sales` | `REAL` | No | Worldwide sales, in millions of units, as reported by the source |

Suggested table definition:

```sql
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
```

**Why not create separate `genres`, `platforms`, and `publishers` tables?** The assessment does not require maintaining those entities independently. They would introduce foreign keys and joins without adding meaningful value for this single-dataset dashboard. Text columns in `games` are adequate.

### 4.3 Virtual view: `regional_sales`

The source CSV stores regional sales in four separate columns. That layout is convenient for storing the original record, but inconvenient when the user wants to select a region or compare regions in a chart.

Create a view that reshapes those columns into rows:

```sql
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
```

A view behaves like a table when queried, but SQLite does not store another copy of the regional records. It derives the rows from `games` when a query runs. `UNION ALL` is intentional: it keeps every region row and does not perform unnecessary duplicate elimination.

Example result:

| game_id | name | platform | release_year | genre | region | sales |
|---:|---|---|---:|---|---|---:|
| 1 | Example Game | PS2 | 2005 | Action | North America | 2.50 |
| 1 | Example Game | PS2 | 2005 | Action | Europe | 1.20 |
| 1 | Example Game | PS2 | 2005 | Action | Japan | 0.50 |
| 1 | Example Game | PS2 | 2005 | Action | Other | 0.60 |

The values above are illustrative only.

**Important:** `global_sales` is not added to this view as a fifth region. Global sales already represents worldwide sales; treating it as another region would double-count sales in regional comparisons.

### 4.4 Indexes

The dataset is small, so indexes are not essential for performance. These indexes are reasonable for the main filter columns and can be created during database initialization:

```sql
CREATE INDEX IF NOT EXISTS idx_games_genre
    ON games(genre);

CREATE INDEX IF NOT EXISTS idx_games_platform
    ON games(platform);

CREATE INDEX IF NOT EXISTS idx_games_release_year
    ON games(release_year);

CREATE INDEX IF NOT EXISTS idx_games_platform_genre_year
    ON games(platform, genre, release_year);
```

Do not add indexes to every column automatically. Indexes use disk space and add work when rows are inserted or updated. Add more only if query profiling shows a need.

### 4.5 Data import and validation

The CSV is imported **once during database setup**, not every time a user changes a dashboard filter.

Import procedure:

1. Read `data/raw/vgsales.csv`.
2. Verify that the expected source columns exist: `Rank`, `Name`, `Platform`, `Year`, `Genre`, `Publisher`, `NA_Sales`, `EU_Sales`, `JP_Sales`, `Other_Sales`, and `Global_Sales`.
3. Map source columns to the SQLite column names shown above.
4. Convert sales fields to numeric values and reject or report rows with invalid or negative sales values.
5. Convert `Year` to an integer. Keep an unknown year as SQL `NULL`; do not replace it with `0`.
6. Exclude records missing essential fields (`Name`, `Platform`, or `Genre`) and report how many were excluded. `Publisher` and `Year` may remain `NULL`.
7. Insert records using a transaction and parameterised statements (`executemany` is suitable).
8. Create the `regional_sales` view and indexes.

For a repeatable local import, either create a fresh database or clear and repopulate `games` inside a transaction. Do not append the CSV on every application startup, because that would duplicate the dataset.

### 4.6 Database initialization and connection example

A minimal connection helper in `database.py` can look like this:

```python
from pathlib import Path
import sqlite3

DB_PATH = Path("data/games.db")


def get_connection() -> sqlite3.Connection:
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(DB_PATH)
    connection.row_factory = sqlite3.Row
    return connection
```

Create the schema and view in an initialization function called by a one-time import script. The dashboard should only open a connection and query the already-prepared database. Use a context manager or `try/finally` to ensure connections are closed.

### 4.7 Filter handling and SQL safety

The dashboard provides four filters:

| Dashboard filter | Database field | Query source |
|---|---|---|
| Genre | `genre` | `games` or `regional_sales` |
| Platform | `platform` | `games` or `regional_sales` |
| Year | `release_year` | `games` or `regional_sales` |
| Region | `region` | `regional_sales` only |

The selected values are passed to query functions. Use SQL placeholders (`?`) for all user-selected values. For multi-select controls, generate the required number of placeholders and pass the values separately. Never concatenate user-provided filter values directly into SQL.

Example of a parameterised query:

```python
sql = """
    SELECT genre, SUM(sales) AS total_sales
    FROM regional_sales
    WHERE platform = ?
      AND region = ?
      AND release_year BETWEEN ? AND ?
    GROUP BY genre
    ORDER BY total_sales DESC
"""

rows = connection.execute(
    sql,
    (selected_platform, selected_region, start_year, end_year),
).fetchall()
```

For optional filters and multi-select filters, `queries.py` should build the `WHERE` conditions from a fixed, internally defined set of column names and bind all selected values as parameters. An empty selection should mean **all values**, not an invalid `IN ()` clause.

## 5. Analytics and Recommendation Queries

All sales values are expressed in **millions of units**, not currency. The query examples below illustrate the main calculations; the actual query functions should add the selected filters using parameterised conditions.

### 5.1 Sales summary / KPI cards

Use the `regional_sales` view so the sales total responds to the selected region filter:

```sql
SELECT
    SUM(sales) AS selected_region_sales,
    COUNT(DISTINCT game_id) AS game_count,
    COUNT(DISTINCT platform) AS platform_count
FROM regional_sales
WHERE region IN ('North America', 'Europe')
  AND genre = 'Action';
```

The filter values above are examples. In the application, use placeholders rather than hard-coded values.

Suggested KPI cards:

- **Sales in selected region(s):** sum of `regional_sales.sales` for the active region selection.
- **Games:** number of distinct game records in the current selection.
- **Platforms:** number of platforms represented in the current selection.
- **Top-selling game:** game with the highest sales across the selected region(s).

If a separate worldwide total is displayed, calculate it from `games.global_sales`. Do not add `global_sales` to regional sales. The sum of regional figures can differ slightly from `global_sales` due to source rounding.

### 5.2 Sales by genre, platform, and region

```sql
SELECT
    genre,
    SUM(sales) AS total_sales
FROM regional_sales
WHERE region = ?
GROUP BY genre
ORDER BY total_sales DESC;
```

Use the same pattern to aggregate by `platform` or `region`. These result sets feed the corresponding Plotly bar charts.

### 5.3 Sales trend by year

```sql
SELECT
    release_year,
    SUM(sales) AS total_sales
FROM regional_sales
WHERE region = ?
  AND release_year IS NOT NULL
GROUP BY release_year
ORDER BY release_year;
```

Rows with an unknown release year can still contribute to non-time-based summaries, but cannot be plotted on the year axis or matched to a selected year range.

### 5.4 Popular games

```sql
SELECT
    game_id,
    name,
    SUM(sales) AS total_sales
FROM regional_sales
WHERE region IN (?, ?)
GROUP BY game_id, name
ORDER BY total_sales DESC
LIMIT 10;
```

This returns the top 10 games by combined sales across the selected regions. Apply genre, platform, and year filters to the same query. Group by `game_id` as well as name so two distinct source records with the same title are not accidentally merged.

### 5.5 Recommendation A — Best genre for each platform and region

First aggregate sales by platform, region, and genre. Then rank genres within each platform-region pair using a window function:

```sql
WITH genre_totals AS (
    SELECT
        platform,
        region,
        genre,
        SUM(sales) AS total_sales,
        COUNT(DISTINCT game_id) AS game_count
    FROM regional_sales
    WHERE release_year BETWEEN ? AND ?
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
ORDER BY platform, region;
```

This returns the top genre for every platform-region pair. `RANK()` preserves ties, so two genres with equal top sales can both be reported. The result includes `game_count` to show how many game records support the total.

### 5.6 Recommendation B — Best historical genre/platform/region combination

```sql
SELECT
    genre,
    platform,
    region,
    SUM(sales) AS total_sales,
    COUNT(DISTINCT game_id) AS game_count
FROM regional_sales
WHERE release_year BETWEEN ? AND ?
GROUP BY genre, platform, region
ORDER BY total_sales DESC
LIMIT 10;
```

The first row is the highest-selling combination in the selected period. Showing the top 10 gives the user context instead of displaying only one result.

### 5.7 Recommendation filter scope

For consistency, the dashboard should display the active filter scope next to each result. The simplest implementation applies all active filters to all dashboard queries. As a result, selecting one genre restricts the recommendation candidates to that genre. The user should clear the Genre filter to compare all genres; likewise, clear Platform or Region to compare across all platforms or regions.

If the implementation later provides an **all-market recommendation** that deliberately ignores one or more filters, label it clearly and explain which filters are ignored. Do not silently produce results from a different scope than the rest of the dashboard.

## 6. Dashboard Layout

### Global sidebar filters

- **Genre:** multi-select; default is all genres.
- **Platform:** multi-select; default is all platforms.
- **Year:** range selector; default is the available year range. Unknown years are not included when a year range is active.
- **Region:** multi-select; default is all four regions.

Every chart, KPI, and table should refresh when a filter changes. Include a reset option to restore all filters.

### Sales Overview

Suggested KPI cards:

1. Sales in selected region(s), in millions of units.
2. Number of games in the current selection.
3. Number of platforms in the current selection.
4. Top-selling game in the current selection.

Suggested charts:

- Sales by genre — bar chart.
- Sales by platform — bar chart.
- Sales over time — line chart.
- Sales by region — bar chart.
- Popular games — ranked table or horizontal bar chart.

### Recommendations

Show two clearly separated sections:

- **Best genre per platform and region:** ranked result table with platform, region, best genre, total sales, and number of games.
- **Best historical combination:** top genre/platform/region combinations ranked by total sales.

Use clear labels and units. A high total may partly reflect a larger number of released games, so show game counts and consider average sales per game as supporting context.

## 7. Project Structure

```text
video-game-sales-dashboard/
├── app.py                       # Streamlit UI and page composition
├── database.py                  # SQLite connection, schema, view, and CSV import
├── queries.py                   # Parameterised SQL query functions
├── data/
│   ├── raw/
│   │   └── vgsales.csv           # Downloaded Kaggle source CSV
│   └── games.db                  # Generated SQLite database
├── scripts/
│   └── import_data.py            # One-time database setup/import command
├── tests/
│   ├── test_database.py
│   └── test_queries.py
├── requirements.txt
├── .gitignore
└── README.md
```

Keep the Python modules focused:

| File | Responsibility |
|---|---|
| `database.py` | Create schema/view/indexes, connect to SQLite, validate and import CSV |
| `queries.py` | Execute sales summaries, chart aggregations, popular-game and recommendation SQL |
| `app.py` | Render filters, KPI cards, charts, recommendation tables, and messages |
| `scripts/import_data.py` | Run the one-time CSV-to-SQLite import |
| `tests/` | Verify database structure and expected query results |

For this assessment, this is enough separation. Avoid adding service classes, repositories, dependency injection, or an API layer unless a concrete requirement appears.

## 8. Installation and Execution

### Prerequisites

- Python 3.10 or newer.
- `vgsales.csv` downloaded from the [Kaggle dataset page](https://www.kaggle.com/datasets/gregorut/videogamesales).

### Setup

```bash
# Clone the repository
 git clone <repository-url>
 cd video-game-sales-dashboard

# Create and activate a virtual environment
 python -m venv .venv
 source .venv/bin/activate       # Linux / macOS
 # .venv\Scripts\activate       # Windows PowerShell

# Install dependencies
 pip install -r requirements.txt

# Put the source CSV here:
# data/raw/vgsales.csv

# Create games.db, import the CSV, and create the view/indexes
 python -m scripts.import_data

# Start the dashboard
 streamlit run app.py
```

The terminal will display the local dashboard URL, usually `http://localhost:8501`.

Suggested `requirements.txt`:

```text
streamlit
pandas
plotly
pytest
```

SQLite and Python's `sqlite3` module are included with standard Python distributions, so no separate SQLite Python package or database server is required. Pin tested package versions before final submission for reproducibility.

## 9. Testing Strategy

Use a temporary SQLite database populated with a small, known test dataset. This verifies the SQL itself without depending on the full Kaggle CSV.

| Test | Expected result |
|---|---|
| Schema creation | `games` contains the expected columns and primary key |
| View creation | Each game produces four regional rows in `regional_sales` |
| Regional mapping | NA, EU, JP, and Other values map to the correct region labels |
| No global double-counting | `global_sales` does not appear as a fifth region |
| Filter queries | Genre, platform, year, and region filters return only matching rows |
| Sales summary | Sum and distinct game count match known test values |
| Popular games | Games are ordered by selected-region sales |
| Best genre | Top genre is calculated separately for every platform-region pair |
| Best combination | Top grouped combination has the maximum expected sales total |
| Ties | Equal top totals are handled consistently |
| Missing year | Unknown years are excluded from year charts but can remain in other summaries |
| Empty selection | No matching records produce a clear empty-state message |

Run the tests:

```bash
pytest -q
```

## 10. Data Limitations

- The dataset represents historical sales and cannot determine what will sell best in the future.
- Sales are reported in millions of units, not revenue or profit.
- The dataset's figures are reported estimates, not audited financial results.
- The dataset is described as containing games with sales above 100,000 copies, which creates selection bias toward higher-selling games.
- Some release years are missing. Keep those values unknown rather than inventing a year.
- `global_sales` may differ slightly from the sum of the four regional sales columns because of rounding. Use `global_sales` for a worldwide metric and the regional columns/view for region-specific metrics.
- Total genre sales are influenced by the number of games released in that genre. Include game counts and, where useful, average sales per game for context.

## 11. Presentation-Day Walkthrough

A clear 5–8 minute walkthrough can follow this order:

1. **Problem and dataset:** introduce the four filters and the questions the dashboard answers.
2. **Database design:** show the `games` table and explain why it stores the original game-level record in one place.
3. **Regional view:** explain how `regional_sales` uses `UNION ALL` to turn four regional columns into rows, without physically duplicating data or adding a fifth global region.
4. **Interactive dashboard:** change genre, platform, year, and region; show KPI cards and charts responding to the selected filters.
5. **Popular games:** explain how SQL groups game records and sums sales across the selected regions.
6. **Recommendations:** explain the `GROUP BY` and window-function ranking for the best genre per platform/region, then show the highest-sales genre/platform/region combination.
7. **Data quality and limitations:** mention missing years, reported estimates, and why historical sales rankings are not future predictions.
8. **Testing:** briefly show the tests using a small SQLite test database.

### Suggested explanation of the database design

"I chose SQLite because the dataset is small and the requirements are mainly filtering, grouping, and ranking. The `games` table stores each original game record once, including its four regional sales fields. I created a `regional_sales` view using `UNION ALL` so that regional analysis can use a normal `region` filter and `GROUP BY` query. The view is virtual, so I don't maintain a duplicated regional table. All dashboard queries use parameterised SQL through Python's `sqlite3` module."

## 12. Possible Future Improvements

These are optional and outside the core assessment scope:

- Add publisher filters and publisher-performance analysis.
- Add average sales per game and market-share comparisons.
- Allow users to download filtered results as CSV.
- Add platform or region comparison views.
- Add a FastAPI backend and separate JavaScript frontend if the application later needs multiple clients or independent deployment.
- Add forecasting only if the objective changes from historical ranking to predicting future sales and a defensible evaluation method is available.

## References

- [Kaggle — Video Game Sales dataset](https://www.kaggle.com/datasets/gregorut/videogamesales)
- [Zenodo — Video Game Sales dataset description](https://zenodo.org/records/5898311)
- [SQLite documentation](https://www.sqlite.org/docs.html)
- [Streamlit documentation](https://docs.streamlit.io/)
