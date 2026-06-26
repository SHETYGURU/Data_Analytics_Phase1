# 🎬 IMDB Movie Dataset Analysis & SQL-Interactive Dashboard

A comprehensive data engineering and interactive analysis pipeline for the **IMDB 5000 Movie Dataset**. This project cleans raw movie metadata, populates a normalized relational MySQL database, runs exploratory SQL queries, and generates both interactive widgets and a static 6-panel analytical dashboard.

---

## 🚀 Key Features

*   **Data Cleaning & Preprocessing**: Drops duplicates (by title, year, director), handles missing release years, and imputes numerical null values (duration, gross, budget) using the median.
*   **Normalized Database Schema**: Stores movie metadata in a relational MySQL database with a split, many-to-many relationship structure for genres to optimize search queries.
*   **Interactive SQL Explorer**: An inline Jupyter dropdown query runner powered by `ipywidgets` to execute predefined complex analysis queries.
*   **Dynamic Visualizations**: Beautiful, interactive charts built using **Plotly Express** with sliders for filtering by years, rating thresholds, and genres.
*   **Feature Analysis & Business Metrics**:
    *   IMDb Rating Distribution histograms.
    *   Box Office Gross Revenue vs. IMDb Ratings with regression lines.
    *   Top 10 genres by average revenue.
    *   Top directors (minimum $N$ movies) by average rating.
    *   Return on Investment (ROI) vs. IMDb Ratings.
    *   Feature correlation matrix (heatmap).
*   **Exportable Analytical Dashboard**: Generates a static 6-panel summary visualization saved automatically as an image.

---

## 📂 Repository Structure

```directory
├── data/
│   └── movie_metadata.csv            # Raw IMDB 5000 movie dataset (approx. 5,043 movies)
├── docs/
│   ├── db_helper_explained.docx      # Technical guide on the DB helper module
│   ├── notebook_explained.docx      # Explanation of the Jupyter Notebook workflows
│   └── presentation_script.docx     # Script mapping to the presentation deck
├── plots/
│   ├── dashboard.png                 # Exported 6-panel analytical dashboard
│   ├── imdb_analytical_dashboard.png # High-res dashboard visual asset
│   └── top_250_rated_movies.csv     # Exported list of top-rated movies
├── src/
│   ├── __init__.py                  # Python package initialization
│   └── db_helper.py                 # Core database helper library (pre-processing, SQL, plotting)
├── IMDB Movie Dataset Analysis.ipynb # Main interactive Jupyter Notebook
├── IMDB_Presentation_Final.pptx     # PowerPoint presentation slide deck
├── config.json                       # MySQL Connection configuration (git-ignored/configured locally)
└── README.md                         # Project documentation (this file)
```

---

## 🛠️ Database Schema Design

The dataset is normalized into a clean, relational structure under the schema name `imdb_analysis`:

```mermaid
erDiagram
    movies ||--o{ genres : "has"
    
    movies {
        int id PK "AUTO_INCREMENT"
        varchar title "Movie Title"
        varchar director "Director Name"
        int year "Release Year"
        int duration "Duration in Minutes"
        decimal rating "IMDb Score (Rating)"
        int votes "Number of Voted Users"
        bigint gross "Gross Box Office Revenue"
        bigint budget "Production Budget"
        varchar content_rating "Content Advisory Rating (PG-13, R, etc.)"
        varchar lead_actor "Lead Actor Name"
        varchar country "Country of Origin"
    }

    genres {
        int movie_id FK "References movies(id)"
        varchar genre "Genre Category (Action, Comedy, etc.)"
    }
```

---

## 💻 Setup & Installation

### 1. Prerequisites
Ensure you have the following installed:
*   [Python 3.8+](https://www.python.org/downloads/)
*   [MySQL Server](https://dev.mysql.com/downloads/mysql/)

### 2. Configure Database Credentials
Create a file named `config.json` in the root directory (if it does not already exist) and populate it with your local MySQL credentials:

```json
{
    "mysql": {
        "host": "localhost",
        "user": "your_username",
        "password": "your_password",
        "database": "imdb_analysis"
    }
}
```

### 3. Install Dependencies
Run the first cell in the Jupyter Notebook, or install the python packages directly via terminal:
```bash
pip install mysql-connector-python pandas numpy plotly matplotlib seaborn ipywidgets jinja2
```

### 4. Running the Project
Launch Jupyter Notebook and open `IMDB Movie Dataset Analysis.ipynb`:
```bash
jupyter notebook
```
Run the notebook cells sequentially to clean the dataset, set up the MySQL tables, populate database entries, explore query results, and interact with the visualizations.

---

## 📊 Analytical Insights & Visualization

### Dashboard Export
The pipeline generates an all-in-one analytical overview exported directly to `plots/dashboard.png`. 

![Analytical Dashboard](plots/dashboard.png)

### Key Metrics Tracked
1. **Rating Distribution**: Most movies cluster around an IMDb score of 6.0 to 7.0.
2. **Revenue vs Rating**: Highlights a strong positive correlation between voter count, IMDb ratings, and box office revenue. High-budget films are concentrated in the 6.0–8.5 rating range.
3. **Top Genres**: Adventure, Action, and Sci-Fi lead in average gross earnings.
4. **Top Directors**: Interactive charts identify directors with the highest average IMDb ratings who have directed at least a configurable number of films.
5. **Feature Correlation**: The correlation heatmap reveals a significant positive relationship between `votes` and `gross` (revenue), suggesting that popular movies generate more revenue and attract more reviews.
6. **ROI vs IMDb Rating**: Illustrates how profitability (ROI %) scales relative to critical reception, helping identify highly profitable low-budget hits.

---

## 🎛️ Usage Examples

You can import and reuse the core functions inside `src/db_helper.py` in your own standalone Python scripts:

```python
from src import db_helper

# 1. Test database connectivity
db_helper.test_connection()

# 2. Query the normalized MySQL database into a Pandas DataFrame
df_top_movies = db_helper.query("""
    SELECT title, rating, gross 
    FROM movies 
    WHERE gross > 100000000 
    ORDER BY rating DESC 
    LIMIT 5
""")
print(df_top_movies)

# 3. Save a fresh copy of the 6-panel dashboard visualizer
db_helper.save_dashboard()
```
