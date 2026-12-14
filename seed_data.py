"""Seed FlixDB with sample shows (SQL) and reviews (MongoDB).

Usage:
    python seed_data.py
    python seed_data.py --reset   # drops and re-creates all data
"""
import argparse
import os
import sys

import mongo_database as mdb
import sql_database as sdb

SHOWS = [
    {"title": "Breaking Bad", "year": 2008, "genre": "Drama",
     "show_type": "series", "description": "A high school chemistry teacher turned methamphetamine manufacturer partners with a former student."},
    {"title": "Inception", "year": 2010, "genre": "Sci-Fi",
     "show_type": "movie", "description": "A thief who steals corporate secrets through the use of dream-sharing technology."},
    {"title": "The Office", "year": 2005, "genre": "Comedy",
     "show_type": "series", "description": "A mockumentary on a group of typical office workers."},
    {"title": "Interstellar", "year": 2014, "genre": "Sci-Fi",
     "show_type": "movie", "description": "A team of explorers travel through a wormhole in space in an attempt to ensure humanity's survival."},
    {"title": "Stranger Things", "year": 2016, "genre": "Sci-Fi",
     "show_type": "series", "description": "A group of kids encounter supernatural forces in a small town."},
    {"title": "The Godfather", "year": 1972, "genre": "Drama",
     "show_type": "movie", "description": "The aging patriarch of an organized crime dynasty transfers control to his reluctant son."},
    {"title": "Chernobyl", "year": 2019, "genre": "Drama",
     "show_type": "series", "description": "A miniseries dramatizing the 1986 Chernobyl nuclear disaster."},
    {"title": "Parasite", "year": 2019, "genre": "Thriller",
     "show_type": "movie", "description": "Class discrimination and economic inequality in modern South Korea."},
    {"title": "Arrested Development", "year": 2003, "genre": "Comedy",
     "show_type": "series", "description": "A wealthy family loses everything and must rely on one another."},
    {"title": "The Dark Knight", "year": 2008, "genre": "Action",
     "show_type": "movie", "description": "Batman faces the Joker, a criminal who plunges Gotham into anarchy."},
    {"title": "Fleabag", "year": 2016, "genre": "Comedy",
     "show_type": "series", "description": "A dry-witted woman navigates life and love in London."},
    {"title": "Arrival", "year": 2016, "genre": "Sci-Fi",
     "show_type": "movie", "description": "A linguist works with the military to communicate with alien lifeforms."},
]

REVIEWS = [
    {"show_title": "Breaking Bad", "username": "alice",
     "text": "The best character development I have ever seen on television. Walter White's transformation is haunting.",
     "tags": "intense, drama, must-watch"},
    {"show_title": "Breaking Bad", "username": "bob",
     "text": "Every season is better than the last. The writing is impeccable and the acting superb.",
     "tags": "intense, crime, binge-worthy"},
    {"show_title": "Breaking Bad", "username": "carol",
     "text": "A slow burn that rewards patience. One of the greatest TV dramas ever made.",
     "tags": "slow-burn, drama, brilliant"},
    {"show_title": "Inception", "username": "alice",
     "text": "Mind-bending premise with stunning visuals. The ending will keep you thinking for days.",
     "tags": "mind-bending, visuals, thought-provoking"},
    {"show_title": "Inception", "username": "dave",
     "text": "Nolan at his best. Each viewing reveals something new.",
     "tags": "rewatch, nolan, complex"},
    {"show_title": "The Office", "username": "carol",
     "text": "The funniest show I have ever seen. Michael Scott is a legendary character.",
     "tags": "funny, comfort-watch, classic"},
    {"show_title": "The Office", "username": "eve",
     "text": "Perfect comfort TV. Watched it three times already.",
     "tags": "funny, comfort-watch, binge-worthy"},
    {"show_title": "Interstellar", "username": "bob",
     "text": "A beautiful meditation on love and time. The score is transcendent.",
     "tags": "emotional, sci-fi, visuals"},
    {"show_title": "Stranger Things", "username": "dave",
     "text": "Great nostalgia trip. Season 1 is near-perfect.",
     "tags": "nostalgic, sci-fi, horror"},
    {"show_title": "The Godfather", "username": "alice",
     "text": "Cinema at its finest. Every frame is a painting.",
     "tags": "classic, crime, masterpiece"},
    {"show_title": "Chernobyl", "username": "bob",
     "text": "Devastating and essential viewing. Historically important and masterfully made.",
     "tags": "intense, historical, must-watch"},
    {"show_title": "Parasite", "username": "carol",
     "text": "Perfectly constructed thriller. Bong Joon-ho is a genius.",
     "tags": "thriller, brilliant, award-winning"},
    {"show_title": "Arrested Development", "username": "eve",
     "text": "Layers upon layers of jokes. Requires multiple rewatches to catch everything.",
     "tags": "funny, clever, rewatch"},
    {"show_title": "The Dark Knight", "username": "dave",
     "text": "Heath Ledger's Joker is unforgettable. The best superhero film ever made.",
     "tags": "action, iconic, superhero"},
    {"show_title": "Fleabag", "username": "alice",
     "text": "Phoebe Waller-Bridge is a genius. Short, sharp, and devastating.",
     "tags": "brilliant, emotional, binge-worthy"},
    {"show_title": "Arrival", "username": "bob",
     "text": "The most intellectually satisfying sci-fi film in years. Linguistically fascinating.",
     "tags": "sci-fi, thought-provoking, emotional"},
]

WATCHLIST = [
    ("alice", "Breaking Bad",    "completed", 10),
    ("alice", "Inception",       "completed", 9),
    ("alice", "Interstellar",    "completed", 8),
    ("alice", "Fleabag",         "completed", 10),
    ("alice", "Stranger Things", "watching",  None),
    ("alice", "Parasite",        "planned",   None),
    ("bob",   "Breaking Bad",    "completed", 9),
    ("bob",   "Chernobyl",       "completed", 10),
    ("bob",   "Arrival",         "completed", 9),
    ("bob",   "The Office",      "watching",  None),
    ("carol", "The Office",      "completed", 10),
    ("carol", "Parasite",        "completed", 9),
    ("carol", "Arrested Development", "watching", None),
    ("dave",  "The Dark Knight", "completed", 10),
    ("dave",  "Stranger Things", "completed", 8),
    ("dave",  "Inception",       "completed", 9),
    ("eve",   "The Office",      "completed", 10),
    ("eve",   "Arrested Development", "completed", 9),
]


def seed(reset=False, sql_db="flixdb.db"):
    sdb.initialize(sql_db)
    mdb.setup_database()

    if reset:
        print("Resetting data...")
        sdb.WatchEntry.delete().execute()
        sdb.Show.delete().execute()
        mdb.reviews_col.delete_many({})

    # --- Seed shows ---
    show_map = {}
    existing = {s["title"]: s["id"] for s in sdb.get_shows()}
    for data in SHOWS:
        if data["title"] in existing:
            show_map[data["title"]] = existing[data["title"]]
        else:
            sid = sdb.create_show(data)
            show_map[data["title"]] = sid
            print(f"  Added show: {data['title']}")

    # --- Seed watchlist ---
    for username, title, status, rating in WATCHLIST:
        if title not in show_map:
            continue
        try:
            sdb.add_to_watchlist(show_map[title], {
                "username": username,
                "status": status,
                "rating": rating,
            })
        except Exception:
            pass

    # --- Seed reviews ---
    all_shows = {s["title"]: s for s in sdb.get_shows()}
    for rev in REVIEWS:
        title = rev["show_title"]
        if title not in all_shows:
            continue
        show = all_shows[title]
        # Skip if this user already reviewed this show.
        existing_reviews = mdb.get_reviews(show_id=show["id"])
        if any(r["username"] == rev["username"] for r in existing_reviews):
            continue
        mdb.create_review({
            "show_id": show["id"],
            "show_title": show["title"],
            "show_genre": show["genre"],
            "username": rev["username"],
            "text": rev["text"],
            "tags": rev["tags"],
        })
        print(f"  Added review by {rev['username']} for {title}")

    print(f"\nSeeded {len(show_map)} shows, {sdb.WatchEntry.select().count()} watchlist entries.")
    print(f"Reviews in MongoDB: {mdb.reviews_col.count_documents({})}")
    sdb.close_connection()
    mdb.close_connection()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Seed FlixDB with sample data.")
    parser.add_argument("--reset", action="store_true", help="Delete all data before seeding.")
    parser.add_argument("--database", default="flixdb.db", help="SQLite database file.")
    args = parser.parse_args()
    seed(reset=args.reset, sql_db=args.database)
