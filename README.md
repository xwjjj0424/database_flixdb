# FlixDB

A movie and TV show tracking platform built with **Flask**, **SQLite (Peewee ORM)**, and **MongoDB (Mongita/PyMongo)**.

Final project for *Advanced Database Systems*, Kent State University.

## Features

- **SQL (Peewee ORM)** — Shows and watchlist entries with constraints, relationships, and indexes
- **MongoDB** — Reviews with flexible tags and atomic helpful-count increments
- **Aggregation pipelines** — Five `$group` / `$unwind` / `$sort` pipelines on the analytics page
- **Full Flask web UI** — Browse, search, review, track, and analyze
- **Embedded tests** — Run with `pytest sql_database.py mongo_database.py`

## Quick Start

```bash
python -m venv .venv
source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt
python seed_data.py
flask --app app run
```

Open http://localhost:5000

## Optional: MongoDB Atlas

```bash
export MONGODB_URI="mongodb+srv://user:pass@cluster.mongodb.net/"
python seed_data.py --reset
flask --app app run
```

## Running Tests

```bash
pytest sql_database.py mongo_database.py -v
```

## Project Structure

```
flixdb/
├── app.py              Flask application (routes)
├── sql_database.py     Peewee ORM: Shows + WatchEntry (SQLite)
├── mongo_database.py   PyMongo/Mongita: reviews collection
├── analytics.py        MongoDB aggregation pipelines
├── seed_data.py        Sample data seeder
├── requirements.txt
└── templates/
    ├── base.html
    ├── index.html      Browse / search shows
    ├── show.html       Show detail + reviews
    ├── watchlist.html  Personal watchlist
    ├── analytics.html  Analytics dashboard
    ├── add_show.html   Add a new show
    └── set_user.html   Set username
```

## Course Concepts Demonstrated

| Concept | File |
|---|---|
| ORM (Peewee) | `sql_database.py` |
| Database constraints | `sql_database.py` (`_normalize_*`) |
| SQL indexes | `sql_database.py` (Show Meta) |
| MongoDB indexes | `mongo_database.py` (INDEXES) |
| MongoDB aggregation | `analytics.py` |
| Flask web app | `app.py` + `templates/` |
| Dual-database architecture | `app.py` imports both modules |
| Embedded tests | Both `*_database.py` files |
