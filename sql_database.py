"""Show and watchlist data layer using Peewee ORM with SQLite.

Demonstrates: ORM models, constraints, relationships, and indexes.
Peewee docs: https://docs.peewee-orm.com/en/latest/
"""
import os
from datetime import datetime

from peewee import (
    DateTimeField,
    ForeignKeyField,
    IntegerField,
    Model,
    SqliteDatabase,
    TextField,
)

# Deferred init so app and tests can point to different files.
db = SqliteDatabase(None)

VALID_STATUSES = {"watching", "completed", "planned", "dropped"}
VALID_TYPES = {"movie", "series"}


class BaseModel(Model):
    class Meta:
        database = db


class Show(BaseModel):
    title = TextField(null=False)
    year = IntegerField(null=False)
    genre = TextField(null=False)
    show_type = TextField(null=False)   # 'movie' or 'series'
    description = TextField(null=True)

    class Meta:
        table_name = "shows"
        indexes = (
            (("title", "year"), False),   # speed up title+year look-ups
        )


class WatchEntry(BaseModel):
    show = ForeignKeyField(Show, backref="watch_entries", on_delete="CASCADE")
    username = TextField(null=False)
    status = TextField(null=False, default="planned")
    rating = IntegerField(null=True)   # 1–10
    notes = TextField(null=True)
    updated_at = DateTimeField(default=datetime.now)

    class Meta:
        table_name = "watch_entries"


# ---------------------------------------------------------------------------
# Connection management
# ---------------------------------------------------------------------------

def initialize(database_file="flixdb.db"):
    db.init(database_file)
    db.connect(reuse_if_open=True)
    db.create_tables([Show, WatchEntry])


def close_connection():
    if not db.is_closed():
        db.close()


# ---------------------------------------------------------------------------
# Validation helpers
# ---------------------------------------------------------------------------

def _normalize_show(data):
    title = (data.get("title") or "").strip()
    if not title:
        raise ValueError("title is required.")
    try:
        year = int(data.get("year", 0))
    except (TypeError, ValueError):
        raise ValueError("year must be a whole number.")
    if not (1888 <= year <= 2030):
        raise ValueError("year must be between 1888 and 2030.")
    genre = (data.get("genre") or "").strip()
    if not genre:
        raise ValueError("genre is required.")
    show_type = (data.get("show_type") or "").strip()
    if show_type not in VALID_TYPES:
        raise ValueError(f"show_type must be one of: {', '.join(sorted(VALID_TYPES))}.")
    description = (data.get("description") or "").strip() or None
    return {
        "title": title,
        "year": year,
        "genre": genre,
        "show_type": show_type,
        "description": description,
    }


def _normalize_watch_entry(data):
    username = (data.get("username") or "").strip()
    if not username:
        raise ValueError("username is required.")
    status = (data.get("status") or "planned").strip()
    if status not in VALID_STATUSES:
        raise ValueError(f"status must be one of: {', '.join(sorted(VALID_STATUSES))}.")
    rating_raw = data.get("rating")
    if rating_raw in (None, ""):
        rating = None
    else:
        try:
            rating = int(rating_raw)
        except (TypeError, ValueError):
            raise ValueError("rating must be a whole number.")
        if not (1 <= rating <= 10):
            raise ValueError("rating must be between 1 and 10.")
    notes = (data.get("notes") or "").strip() or None
    return {
        "username": username,
        "status": status,
        "rating": rating,
        "notes": notes,
        "updated_at": datetime.now(),
    }


# ---------------------------------------------------------------------------
# Serializers
# ---------------------------------------------------------------------------

def show_to_dict(show):
    return {
        "id": show.id,
        "title": show.title,
        "year": show.year,
        "genre": show.genre,
        "show_type": show.show_type,
        "description": show.description,
    }


def watch_entry_to_dict(entry):
    return {
        "id": entry.id,
        "show_id": entry.show_id,
        "show_title": entry.show.title,
        "show_genre": entry.show.genre,
        "username": entry.username,
        "status": entry.status,
        "rating": entry.rating,
        "notes": entry.notes,
        "updated_at": str(entry.updated_at),
    }


# ---------------------------------------------------------------------------
# Show CRUD
# ---------------------------------------------------------------------------

def get_shows(search=None, genre=None, show_type=None):
    query = Show.select().order_by(Show.title)
    if search:
        query = query.where(Show.title.contains(search))
    if genre:
        query = query.where(Show.genre == genre)
    if show_type:
        query = query.where(Show.show_type == show_type)
    return [show_to_dict(s) for s in query]


def get_show(show_id):
    show = Show.get_or_none(Show.id == int(show_id))
    return None if show is None else show_to_dict(show)


def create_show(data):
    show = Show.create(**_normalize_show(data))
    return show.id


def update_show(show_id, data):
    show = Show.get_or_none(Show.id == int(show_id))
    if show is None:
        raise LookupError("show not found.")
    Show.update(**_normalize_show(data)).where(Show.id == int(show_id)).execute()


def delete_show(show_id):
    if Show.get_or_none(Show.id == int(show_id)) is None:
        raise LookupError("show not found.")
    Show.delete().where(Show.id == int(show_id)).execute()


def get_genres():
    return [row.genre for row in Show.select(Show.genre).distinct().order_by(Show.genre)]


# ---------------------------------------------------------------------------
# Watchlist CRUD
# ---------------------------------------------------------------------------

def get_watchlist(username):
    entries = (
        WatchEntry.select(WatchEntry, Show)
        .join(Show)
        .where(WatchEntry.username == username)
        .order_by(WatchEntry.updated_at.desc())
    )
    return [watch_entry_to_dict(e) for e in entries]


def get_watch_entry(show_id, username):
    entry = (
        WatchEntry.select(WatchEntry, Show)
        .join(Show)
        .where(
            (WatchEntry.show_id == int(show_id))
            & (WatchEntry.username == username)
        )
        .first()
    )
    return None if entry is None else watch_entry_to_dict(entry)


def add_to_watchlist(show_id, data):
    show = Show.get_or_none(Show.id == int(show_id))
    if show is None:
        raise LookupError("show not found.")
    values = _normalize_watch_entry(data)
    existing = WatchEntry.get_or_none(
        (WatchEntry.show_id == int(show_id)) & (WatchEntry.username == values["username"])
    )
    if existing:
        WatchEntry.update(**values).where(WatchEntry.id == existing.id).execute()
        return existing.id
    entry = WatchEntry.create(show=show, **values)
    return entry.id


def remove_from_watchlist(entry_id):
    WatchEntry.delete().where(WatchEntry.id == int(entry_id)).execute()


def get_watchlist_stats(username):
    entries = get_watchlist(username)
    rated = [e for e in entries if e["rating"] is not None]
    return {
        "total": len(entries),
        "by_status": {s: sum(1 for e in entries if e["status"] == s) for s in VALID_STATUSES},
        "avg_rating": round(sum(e["rating"] for e in rated) / len(rated), 1) if rated else None,
    }


# ---------------------------------------------------------------------------
# Embedded tests (run with: pytest sql_database.py)
# ---------------------------------------------------------------------------

def _seed_test_db():
    shows = [
        {"title": "Breaking Bad", "year": 2008, "genre": "Drama", "show_type": "series",
         "description": "A chemistry teacher turns to crime."},
        {"title": "Inception", "year": 2010, "genre": "Sci-Fi", "show_type": "movie",
         "description": "Dreams within dreams."},
        {"title": "The Office", "year": 2005, "genre": "Comedy", "show_type": "series",
         "description": "Mockumentary about office life."},
    ]
    return [create_show(s) for s in shows]


def test_create_show_and_get_show():
    close_connection()
    initialize(":memory:")
    show_id = create_show({"title": "Test Show", "year": 2020, "genre": "Drama", "show_type": "movie"})
    show = get_show(show_id)
    assert show is not None
    assert show["title"] == "Test Show"
    assert show["year"] == 2020
    assert show["show_type"] == "movie"
    close_connection()


def test_get_shows_search():
    close_connection()
    initialize(":memory:")
    _seed_test_db()
    results = get_shows(search="Breaking")
    assert len(results) == 1
    assert results[0]["title"] == "Breaking Bad"
    close_connection()


def test_get_shows_filter_genre():
    close_connection()
    initialize(":memory:")
    _seed_test_db()
    results = get_shows(genre="Sci-Fi")
    assert len(results) == 1
    assert results[0]["genre"] == "Sci-Fi"
    close_connection()


def test_create_show_requires_title():
    import pytest
    close_connection()
    initialize(":memory:")
    with pytest.raises(ValueError, match="title is required"):
        create_show({"title": "", "year": 2020, "genre": "Drama", "show_type": "movie"})
    close_connection()


def test_create_show_rejects_invalid_year():
    import pytest
    close_connection()
    initialize(":memory:")
    with pytest.raises(ValueError, match="1888"):
        create_show({"title": "X", "year": 1800, "genre": "Drama", "show_type": "movie"})
    close_connection()


def test_create_show_rejects_invalid_type():
    import pytest
    close_connection()
    initialize(":memory:")
    with pytest.raises(ValueError, match="show_type"):
        create_show({"title": "X", "year": 2020, "genre": "Drama", "show_type": "cartoon"})
    close_connection()


def test_update_show():
    close_connection()
    initialize(":memory:")
    ids = _seed_test_db()
    update_show(ids[0], {"title": "Updated", "year": 2009, "genre": "Thriller", "show_type": "series"})
    show = get_show(ids[0])
    assert show["title"] == "Updated"
    assert show["genre"] == "Thriller"
    close_connection()


def test_delete_show():
    close_connection()
    initialize(":memory:")
    ids = _seed_test_db()
    delete_show(ids[0])
    assert get_show(ids[0]) is None
    close_connection()


def test_watchlist_add_and_get():
    close_connection()
    initialize(":memory:")
    ids = _seed_test_db()
    add_to_watchlist(ids[0], {"username": "alice", "status": "completed", "rating": 9})
    entries = get_watchlist("alice")
    assert len(entries) == 1
    assert entries[0]["status"] == "completed"
    assert entries[0]["rating"] == 9
    close_connection()


def test_watchlist_upsert():
    close_connection()
    initialize(":memory:")
    ids = _seed_test_db()
    add_to_watchlist(ids[0], {"username": "bob", "status": "planned"})
    add_to_watchlist(ids[0], {"username": "bob", "status": "completed", "rating": 8})
    entries = get_watchlist("bob")
    assert len(entries) == 1
    assert entries[0]["status"] == "completed"
    assert entries[0]["rating"] == 8
    close_connection()


def test_watchlist_rating_out_of_range():
    import pytest
    close_connection()
    initialize(":memory:")
    ids = _seed_test_db()
    with pytest.raises(ValueError, match="1 and 10"):
        add_to_watchlist(ids[0], {"username": "alice", "status": "completed", "rating": 11})
    close_connection()


def test_watchlist_stats():
    close_connection()
    initialize(":memory:")
    ids = _seed_test_db()
    add_to_watchlist(ids[0], {"username": "alice", "status": "completed", "rating": 10})
    add_to_watchlist(ids[1], {"username": "alice", "status": "watching"})
    stats = get_watchlist_stats("alice")
    assert stats["total"] == 2
    assert stats["by_status"]["completed"] == 1
    assert stats["avg_rating"] == 10.0
    close_connection()


if __name__ == "__main__":
    close_connection()
    initialize(":memory:")
    test_create_show_and_get_show()
    initialize(":memory:")
    test_get_shows_search()
    initialize(":memory:")
    test_get_shows_filter_genre()
    initialize(":memory:")
    test_update_show()
    initialize(":memory:")
    test_delete_show()
    initialize(":memory:")
    test_watchlist_add_and_get()
    initialize(":memory:")
    test_watchlist_upsert()
    initialize(":memory:")
    test_watchlist_stats()
    close_connection()
    print("sql_database: all checks passed.")
