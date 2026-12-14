"""Review data layer backed by MongoDB via PyMongo (or Mongita for local dev).

Demonstrates: document storage, indexes, flexible schema, embedded arrays.

Production: set MONGODB_URI in the environment to use MongoDB Atlas.
Local dev:  leave MONGODB_URI unset to use Mongita (file-based, no server).

PyMongo docs:  https://www.mongodb.com/docs/languages/python/pymongo-driver/
Mongita docs:  https://mongita.readthedocs.io/
"""
import os
from datetime import datetime, timezone

from bson.objectid import ObjectId

try:
    from mongita import MongitaClientDisk, MongitaClientMemory
except ImportError:  # pragma: no cover
    MongitaClientDisk = MongitaClientMemory = None

try:
    from pymongo import MongoClient
    from pymongo.server_api import ServerApi
except ImportError:  # pragma: no cover
    MongoClient = None

# Module-level handles set by initialize().
client = None
db = None
reviews_col = None

# Indexes to ensure on startup.
# Format: (collection_name, [(field, direction)], index_name, options)
INDEXES = [
    ("reviews", [("show_id", 1)], "reviews_show_id", {}),
    ("reviews", [("username", 1)], "reviews_username", {}),
    ("reviews", [("tags", 1)], "reviews_tags", {}),
    ("reviews", [("created_at", -1)], "reviews_created_at", {}),
]


class NotFoundError(LookupError):
    pass


# ---------------------------------------------------------------------------
# Connection management
# ---------------------------------------------------------------------------

def initialize(database_name="flixdb", client_factory=None):
    global client, db, reviews_col
    close_connection()
    if client_factory is not None:
        client = client_factory()
    else:
        uri = os.environ.get("MONGODB_URI")
        if uri:
            if MongoClient is None:
                raise RuntimeError("Install pymongo to use MONGODB_URI.")
            client = MongoClient(uri, server_api=ServerApi("1"), serverSelectionTimeoutMS=10000)
            client.admin.command("ping")
        else:
            if MongitaClientDisk is None:
                raise RuntimeError("Install mongita or set MONGODB_URI.")
            client = MongitaClientDisk(".mongita_db")
    db = client[database_name]
    reviews_col = db.reviews


def ensure_indexes():
    """Create indexes defined in INDEXES. Idempotent."""
    collections = {"reviews": reviews_col}
    created = []
    for col_name, keys, name, opts in INDEXES:
        try:
            collections[col_name].create_index(keys, name=name, **opts)
            created.append(name)
        except Exception:
            pass   # Mongita does not support named indexes; silently skip.
    return created


def setup_database(database_name="flixdb", client_factory=None):
    initialize(database_name, client_factory=client_factory)
    reviews_col.count_documents({})
    ensure_indexes()


def close_connection():
    global client, db, reviews_col
    if client is not None:
        try:
            client.close()
        except Exception:
            pass
    client = db = reviews_col = None


# ---------------------------------------------------------------------------
# Validation helpers
# ---------------------------------------------------------------------------

def _require_text(value, field_name):
    text = (value or "").strip()
    if not text:
        raise ValueError(f"{field_name} is required.")
    return text


def _normalize_tags(raw):
    if isinstance(raw, list):
        return [t.strip().lower() for t in raw if t.strip()]
    if isinstance(raw, str):
        return [t.strip().lower() for t in raw.split(",") if t.strip()]
    return []


def _to_object_id(value, field_name="id"):
    from bson.errors import InvalidId
    try:
        return ObjectId(str(value))
    except (InvalidId, TypeError) as exc:
        raise ValueError(f"{field_name} must be a valid id.") from exc


# ---------------------------------------------------------------------------
# Serializer
# ---------------------------------------------------------------------------

def review_to_dict(review):
    return {
        "id": str(review["_id"]),
        "show_id": review["show_id"],
        "show_title": review.get("show_title", ""),
        "show_genre": review.get("show_genre", ""),
        "username": review["username"],
        "text": review["text"],
        "tags": review.get("tags", []),
        "helpful_count": review.get("helpful_count", 0),
        "created_at": review.get("created_at", ""),
    }


# ---------------------------------------------------------------------------
# Review CRUD
# ---------------------------------------------------------------------------

def get_reviews(show_id=None, username=None, limit=50):
    query = {}
    if show_id is not None:
        query["show_id"] = int(show_id)
    if username is not None:
        query["username"] = username
    cursor = reviews_col.find(query).sort("created_at", -1).limit(limit)
    return [review_to_dict(r) for r in cursor]


def get_review(review_id):
    obj_id = _to_object_id(review_id)
    doc = reviews_col.find_one({"_id": obj_id})
    return None if doc is None else review_to_dict(doc)


def create_review(data):
    username = _require_text(data.get("username"), "username")
    text = _require_text(data.get("text"), "text")
    show_id = data.get("show_id")
    if show_id is None:
        raise ValueError("show_id is required.")
    tags = _normalize_tags(data.get("tags", []))
    doc = {
        "show_id": int(show_id),
        "show_title": data.get("show_title", ""),
        "show_genre": data.get("show_genre", ""),
        "username": username,
        "text": text,
        "tags": tags,
        "helpful_count": 0,
        "created_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S"),
    }
    result = reviews_col.insert_one(doc)
    return str(result.inserted_id)


def mark_helpful(review_id):
    obj_id = _to_object_id(review_id)
    doc = reviews_col.find_one({"_id": obj_id})
    if doc is None:
        raise NotFoundError("review not found.")
    reviews_col.update_one({"_id": obj_id}, {"$inc": {"helpful_count": 1}})


def delete_review(review_id):
    obj_id = _to_object_id(review_id)
    if reviews_col.find_one({"_id": obj_id}) is None:
        raise NotFoundError("review not found.")
    reviews_col.delete_one({"_id": obj_id})


def get_review_count(show_id):
    return reviews_col.count_documents({"show_id": int(show_id)})


# ---------------------------------------------------------------------------
# Embedded tests (run with: pytest mongo_database.py)
# ---------------------------------------------------------------------------

def _seed_test_reviews(show_ids):
    reviews = [
        {"show_id": show_ids[0], "show_title": "Breaking Bad", "show_genre": "Drama",
         "username": "alice", "text": "Absolutely brilliant writing.",
         "tags": ["dramatic", "intense", "must-watch"]},
        {"show_id": show_ids[0], "show_title": "Breaking Bad", "show_genre": "Drama",
         "username": "bob", "text": "Best show ever made.",
         "tags": ["intense", "crime"]},
        {"show_id": show_ids[1], "show_title": "Inception", "show_genre": "Sci-Fi",
         "username": "alice", "text": "Mind-bending visuals.",
         "tags": ["mind-bending", "sci-fi"]},
    ]
    return [create_review(r) for r in reviews]


def test_create_and_get_review():
    setup_database("pytest_mongo", client_factory=MongitaClientMemory)
    reviews_col.delete_many({})
    rid = create_review({
        "show_id": 1, "show_title": "Test", "show_genre": "Drama",
        "username": "alice", "text": "Great show.", "tags": "good, fun",
    })
    review = get_review(rid)
    assert review is not None
    assert review["username"] == "alice"
    assert "good" in review["tags"]
    assert "fun" in review["tags"]
    close_connection()


def test_get_reviews_by_show():
    setup_database("pytest_mongo", client_factory=MongitaClientMemory)
    reviews_col.delete_many({})
    _seed_test_reviews([1, 2])
    results = get_reviews(show_id=1)
    assert len(results) == 2
    close_connection()


def test_create_review_requires_text():
    import pytest
    setup_database("pytest_mongo", client_factory=MongitaClientMemory)
    reviews_col.delete_many({})
    with pytest.raises(ValueError, match="text is required"):
        create_review({"show_id": 1, "username": "alice", "text": ""})
    close_connection()


def test_create_review_requires_username():
    import pytest
    setup_database("pytest_mongo", client_factory=MongitaClientMemory)
    reviews_col.delete_many({})
    with pytest.raises(ValueError, match="username is required"):
        create_review({"show_id": 1, "username": "", "text": "Great."})
    close_connection()


def test_mark_helpful():
    setup_database("pytest_mongo", client_factory=MongitaClientMemory)
    reviews_col.delete_many({})
    rid = create_review({
        "show_id": 1, "username": "alice", "text": "Great.", "show_title": "X", "show_genre": "Drama",
    })
    mark_helpful(rid)
    mark_helpful(rid)
    review = get_review(rid)
    assert review["helpful_count"] == 2
    close_connection()


def test_delete_review():
    setup_database("pytest_mongo", client_factory=MongitaClientMemory)
    reviews_col.delete_many({})
    rid = create_review({
        "show_id": 1, "username": "alice", "text": "Great.", "show_title": "X", "show_genre": "Drama",
    })
    delete_review(rid)
    assert get_review(rid) is None
    close_connection()


if __name__ == "__main__":
    test_create_and_get_review()
    test_get_reviews_by_show()
    test_mark_helpful()
    test_delete_review()
    print("mongo_database: all checks passed.")
