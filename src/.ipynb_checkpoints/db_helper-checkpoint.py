"""
db_helper.py — Database helper for IMDB 5000 Movie Analysis
Handles MySQL connection, schema setup, queries, and Plotly charts.
"""

import os, sys, json, warnings
import mysql.connector
import pandas as pd, numpy as np
import plotly.express as px
import plotly.graph_objects as go

# ──────────────────────────────────────────────
# DATABASE CONNECTION
# ──────────────────────────────────────────────

def _load_config():
    """Read MySQL credentials from config.json."""
    path = os.path.join(os.path.dirname(__file__), "..", "config.json")
    return json.load(open(path, encoding="utf-8"))["mysql"]

def get_connection(database=None):
    """Return a MySQL connection. Optionally connect to a specific database."""
    c = _load_config()
    params = dict(host=c["host"], user=c["user"], password=c["password"], use_pure=True)
    if database:
        params["database"] = database
    return mysql.connector.connect(**params)

def test_connection():
    """Test MySQL connectivity and print result."""
    try:
        get_connection().close()
        print("Connected to MySQL successfully!")
        return True
    except Exception as e:
        print(f"Connection failed: {e}")
        return False

# ──────────────────────────────────────────────
# DATA PREPROCESSING
# ──────────────────────────────────────────────

def preprocess(df):
    """Clean and rename columns. Fill missing values and remove duplicates."""
    df = df.copy()
    # Keep only useful columns and rename for clarity
    df = df[["movie_title", "director_name", "genres", "title_year",
             "duration", "imdb_score", "num_voted_users", "gross",
             "budget", "content_rating", "actor_1_name", "country"]].copy()
    df.columns = ["title", "director", "genres", "year", "duration",
                   "rating", "votes", "gross", "budget",
                   "content_rating", "lead_actor", "country"]
    # Clean title whitespace
    df["title"] = df["title"].str.strip()
    
    # Deduplicate
    before_dedup = len(df)
    df = df.drop_duplicates(subset=["title", "year", "director"])
    dedup_dropped = before_dedup - len(df)
    
    # Drop rows without year
    before_year = len(df)
    df = df.dropna(subset=["year"])
    df["year"] = df["year"].astype(int)
    year_dropped = before_year - len(df)
    
    # Fill numeric nulls with median
    for col in ["duration", "gross", "budget"]:
        df[col] = df[col].fillna(df[col].median())
        
    print(f"Cleaned {len(df)} movies (removed {dedup_dropped} duplicates, dropped {year_dropped} rows with missing year, filled nulls with median)")
    return df


# ──────────────────────────────────────────────
# DATABASE SCHEMA & DATA LOADING
# ──────────────────────────────────────────────

def create_schema(df):
    """Create imdb_analysis database, movies + genres tables, and load data."""
    conn = get_connection()
    cur = conn.cursor()
    try:
        # Create database
        for q in ["DROP DATABASE IF EXISTS imdb_analysis",
                   "CREATE DATABASE imdb_analysis", "USE imdb_analysis"]:
            cur.execute(q)

        # Movies table
        cur.execute("""CREATE TABLE movies (
            id INT AUTO_INCREMENT PRIMARY KEY,
            title VARCHAR(255), director VARCHAR(255),
            year INT, duration INT, rating DECIMAL(3,1),
            votes INT, gross BIGINT, budget BIGINT,
            content_rating VARCHAR(20), lead_actor VARCHAR(255),
            country VARCHAR(100)
        )""")

        # Genres table (many-to-many)
        cur.execute("""CREATE TABLE genres (
            movie_id INT, genre VARCHAR(50),
            FOREIGN KEY (movie_id) REFERENCES movies(id)
        )""")

        # Insert movies
        movie_data = []
        for _, r in df.iterrows():
            movie_data.append((
                r["title"], r["director"], int(r["year"]), int(r["duration"]),
                float(r["rating"]), int(r["votes"]),
                int(r["gross"]) if pd.notnull(r["gross"]) else None,
                int(r["budget"]) if pd.notnull(r["budget"]) else None,
                r["content_rating"] if pd.notnull(r.get("content_rating")) else None,
                r["lead_actor"] if pd.notnull(r.get("lead_actor")) else None,
                r["country"] if pd.notnull(r.get("country")) else None
            ))
        cur.executemany("""INSERT INTO movies
            (title,director,year,duration,rating,votes,gross,budget,content_rating,lead_actor,country)
            VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)""", movie_data)

        # Insert genres (split pipe-separated values)
        genre_data = []
        for i, (_, r) in enumerate(df.iterrows(), 1):
            if pd.notnull(r["genres"]):
                for g in r["genres"].split("|"):
                    genre_data.append((i, g.strip()))
        cur.executemany("INSERT INTO genres VALUES (%s,%s)", genre_data)

        conn.commit()
        unique_genres = set(g for _, g in genre_data)
        print(f"Database ready: {len(movie_data)} movies, {len(unique_genres)} genres loaded.")
        return True
    except Exception as e:
        print(f"Schema creation failed: {e}")
        return False
    finally:
        cur.close(); conn.close()

# ──────────────────────────────────────────────
# QUERY HELPERS
# ──────────────────────────────────────────────

_cache = {}

def query(sql):
    """Run a SQL query and return a DataFrame."""
    conn = get_connection(database="imdb_analysis")
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        result = pd.read_sql(sql, conn)
    conn.close()
    return result

def get_movies():
    """Get all movies with genres (cached)."""
    if "movies" not in _cache:
        _cache["movies"] = query("""
            SELECT m.*, GROUP_CONCAT(g.genre) as all_genres
            FROM movies m LEFT JOIN genres g ON m.id = g.movie_id
            GROUP BY m.id
        """)
    return _cache["movies"]

def get_genre_list():
    """Get sorted list of unique genres (cached)."""
    if "genres" not in _cache:
        genres = query("SELECT DISTINCT genre FROM genres ORDER BY genre")
        _cache["genres"] = ["All"] + genres["genre"].tolist()
    return _cache["genres"]

# ──────────────────────────────────────────────
# FILTERING
# ──────────────────────────────────────────────

def filter_movies(genre="All", year_range=(1916, 2016)):
    """Filter the cached movie data by genre and year range."""
    df = get_movies()
    if genre != "All":
        df = df[df["all_genres"].apply(
            lambda x: genre in x.split(",") if pd.notnull(x) else False)]
    return df[(df["year"] >= year_range[0]) & (df["year"] <= year_range[1])]

# ──────────────────────────────────────────────
# PLOTLY CHARTS
# ──────────────────────────────────────────────

def _theme(fig, title):
    """Apply a clean minimal theme to a Plotly figure."""
    fig.update_layout(
        title=title, template="plotly_white",
        margin=dict(l=40, r=40, t=50, b=40), height=420,
        bargap=0.3
    )
    return fig

def _show(fig):
    """Show figure only when running inside Jupyter (not headless)."""
    if not getattr(sys, '_headless', False):
        fig.show()

def plot_ratings(genre="All", year_range=(1916, 2016), bins=20):
    """Histogram of IMDb ratings."""
    df = filter_movies(genre, year_range)
    fig = px.histogram(df, x="rating", nbins=bins)
    _show(_theme(fig, f"Rating Distribution — {genre} ({year_range[0]}–{year_range[1]})"))

def plot_revenue_vs_rating(genre="All", year_range=(1916, 2016), min_votes=10000):
    """Scatter plot: gross revenue vs IMDb rating."""
    df = filter_movies(genre, year_range)
    df = df[df["votes"] >= min_votes].dropna(subset=["gross"])
    fig = px.scatter(df, x="rating", y="gross", hover_data=["title", "director"],
                     opacity=0.5)
    # Add regression line
    if len(df) >= 2:
        m, c = np.polyfit(df["rating"], df["gross"], 1)
        x = np.linspace(df["rating"].min(), df["rating"].max(), 50)
        fig.add_trace(go.Scatter(x=x, y=m*x+c, mode="lines",
                                  line=dict(color="red", width=2), name="Trend"))
    _show(_theme(fig, f"Revenue vs Rating — {genre} ({year_range[0]}–{year_range[1]})"))

def plot_top_genres(year_range=(1916, 2016), min_rating=5.0):
    """Horizontal bar chart: top genres by average gross revenue."""
    df = get_movies()
    df = df[(df["year"] >= year_range[0]) & (df["year"] <= year_range[1])
            & (df["rating"] >= min_rating)]
    rows = [{"genre": g.strip(), "gross": r["gross"]}
            for _, r in df.iterrows() if pd.notnull(r["all_genres"])
            for g in r["all_genres"].split(",")]
    if not rows:
        print("No data found."); return
    gdf = pd.DataFrame(rows).dropna().groupby("genre")["gross"].mean().reset_index()
    gdf = gdf.sort_values("gross").tail(10)
    fig = px.bar(gdf, x="gross", y="genre", orientation="h")
    _show(_theme(fig, f"Top Genres by Avg Revenue ({year_range[0]}–{year_range[1]})"))

def plot_top_directors(genre="All", year_range=(1916, 2016), min_movies=3):
    """Horizontal bar: top directors by average rating."""
    df = filter_movies(genre, year_range)
    ddf = df.groupby("director").agg(
        count=("director", "size"), avg_rating=("rating", "mean")
    ).reset_index().query(f"count >= {min_movies}")
    ddf = ddf.sort_values("avg_rating").tail(10)
    if ddf.empty:
        print("No directors found."); return
    fig = px.bar(ddf, x="avg_rating", y="director", orientation="h")
    _show(_theme(fig, f"Top Directors — {genre} ({year_range[0]}–{year_range[1]})"))

def plot_correlation():
    """Heatmap of feature correlations."""
    df = get_movies()[["rating", "votes", "gross", "budget", "duration"]].dropna()
    fig = px.imshow(df.corr(), text_auto=".2f", color_continuous_scale="RdBu_r",
                    zmin=-1, zmax=1)
    _show(_theme(fig, "Feature Correlation Heatmap"))

def plot_votes_vs_rating(genre="All", year_range=(1916, 2016)):
    """Scatter: number of votes vs rating."""
    df = filter_movies(genre, year_range)
    fig = px.scatter(df, x="rating", y="votes", hover_data=["title"], opacity=0.4)
    _show(_theme(fig, f"Votes vs Rating — {genre} ({year_range[0]}–{year_range[1]})"))

def plot_roi_vs_rating(genre="All", year_range=(1916, 2016), max_roi=1000):
    """Scatter: ROI (%) vs IMDb rating."""
    df = filter_movies(genre, year_range)
    df = df.copy()
    # Calculate ROI (%)
    df["roi"] = ((df["gross"] - df["budget"]) / df["budget"]) * 100
    # Filter to avoid extreme outliers distorting the plot
    df_filtered = df[df["roi"] <= max_roi]
    
    fig = px.scatter(
        df_filtered, x="rating", y="roi",
        hover_data=["title", "director", "gross", "budget"],
        labels={"rating": "IMDb Rating", "roi": "ROI (%)"},
        opacity=0.6
    )
    # Add regression trend line if enough data exists
    if len(df_filtered) >= 2:
        m, c = np.polyfit(df_filtered["rating"], df_filtered["roi"], 1)
        x = np.linspace(df_filtered["rating"].min(), df_filtered["rating"].max(), 50)
        fig.add_trace(go.Scatter(x=x, y=m*x+c, mode="lines",
                                  line=dict(color="red", width=2), name="Trend"))
    _show(_theme(fig, f"Return on Investment (ROI) vs Rating — {genre} ({year_range[0]}–{year_range[1]})"))

# ──────────────────────────────────────────────
# STATIC DASHBOARD EXPORT
# ──────────────────────────────────────────────

def save_dashboard():
    """Export a 6-panel matplotlib dashboard as PNG."""
    import matplotlib.pyplot as plt, seaborn as sns
    df = get_movies()
    sns.set_theme(style="whitegrid")
    fig, ax = plt.subplots(3, 2, figsize=(16, 20))
    fig.suptitle("IMDB 5000 Movie Analytics Dashboard", fontsize=16, fontweight="bold")

    # 1. Rating distribution
    sns.histplot(df["rating"], bins=25, kde=True, ax=ax[0,0])
    ax[0,0].set_title("1. Rating Distribution")

    # 2. Revenue vs Rating
    tmp = df.dropna(subset=["gross"])
    sns.regplot(data=tmp, x="rating", y="gross", scatter_kws={"alpha":0.3}, ax=ax[0,1])
    ax[0,1].set_title("2. Revenue vs Rating")

    # 3. Top Genres
    rows = [{"genre": g.strip(), "gross": r["gross"]}
            for _, r in df.iterrows() if pd.notnull(r["all_genres"])
            for g in r["all_genres"].split(",")]
    gdf = pd.DataFrame(rows).dropna().groupby("genre")["gross"].mean().sort_values().tail(10).reset_index()
    sns.barplot(data=gdf, x="gross", y="genre", ax=ax[1,0])
    ax[1,0].set_title("3. Top Genres by Avg Revenue")

    # 4. Top Directors
    ddf = df.groupby("director").agg(n=("director","size"), avg=("rating","mean")).reset_index()
    ddf = ddf.query("n >= 3").sort_values("avg").tail(10)
    sns.barplot(data=ddf, x="avg", y="director", ax=ax[1,1])
    ax[1,1].set_title("4. Top Directors by Avg Rating")

    # 5. Correlation
    corr = df[["rating","votes","gross","budget","duration"]].dropna().corr()
    sns.heatmap(corr, annot=True, cmap="coolwarm", fmt=".2f", vmin=-1, vmax=1, ax=ax[2,0])
    ax[2,0].set_title("5. Correlation Heatmap")

    # 6. Votes vs Rating
    sns.scatterplot(data=df, x="rating", y="votes", alpha=0.3, ax=ax[2,1])
    ax[2,1].set_title("6. Votes vs Rating")

    fig.tight_layout(rect=[0, 0, 1, 0.97])
    os.makedirs("plots", exist_ok=True)
    plt.savefig("plots/dashboard.png", dpi=150)
    plt.close(fig)
    print("Dashboard saved to plots/dashboard.png")
