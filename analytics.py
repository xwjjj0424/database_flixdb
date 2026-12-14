"""MongoDB aggregation pipelines for FlixDB analytics.

Chapter 17 pattern: MongoDB computes the summary; Python only submits it.

When MONGODB_URI is set (real MongoDB / Atlas), native aggregation pipelines run.
When using Mongita (local dev), equivalent Python code runs instead — the results
are identical; only the execution site differs. Each function documents the
MongoDB pipeline that would run on Atlas.
"""
import mongo_database as mdb
import sql_database as sdb


def _supports_aggregation():
    """Return True if the current MongoDB client supports native aggregation."""
    try:
        list(mdb.reviews_col.aggregate([{"$limit": 1}]))
        return True
    except (NotImplementedError, AttributeError):
        return False


# ---------------------------------------------------------------------------
# Aggregation helpers for Mongita (Python fallbacks)
# ---------------------------------------------------------------------------

def _all_reviews():
    return list(mdb.reviews_col.find({}).limit(10000))


def _most_reviewed_shows_python(limit):
    from collections import defaultdict
    counts = defaultdict(lambda: {"show_title": "", "review_count": 0, "helpful_total": 0})
    for doc in _all_reviews():
        sid = doc["show_id"]
        counts[sid]["show_title"] = doc.get("show_title", "")
        counts[sid]["review_count"] += 1
        counts[sid]["helpful_total"] += doc.get("helpful_count", 0)
    result = []
    for sid, data in counts.items():
        rc = data["review_count"]
        result.append({
            "show_id": sid,
            "show_title": data["show_title"],
            "review_count": rc,
            "avg_helpful": round(data["helpful_total"] / rc, 1) if rc else 0,
        })
    result.sort(key=lambda x: x["review_count"], reverse=True)
    return result[:limit]


def _top_tags_python(limit):
    from collections import Counter
    counter = Counter()
    for doc in _all_reviews():
        for tag in doc.get("tags", []):
            counter[tag] += 1
    return [{"tag": tag, "count": count} for tag, count in counter.most_common(limit)]


def _review_activity_by_genre_python(limit):
    from collections import defaultdict
    genres = defaultdict(lambda: {"review_count": 0, "reviewers": set()})
    for doc in _all_reviews():
        g = doc.get("show_genre", "Unknown")
        genres[g]["review_count"] += 1
        genres[g]["reviewers"].add(doc.get("username", ""))
    result = [
        {
            "genre": g,
            "review_count": data["review_count"],
            "unique_reviewer_count": len(data["reviewers"]),
        }
        for g, data in genres.items()
    ]
    result.sort(key=lambda x: x["review_count"], reverse=True)
    return result[:limit]


def _most_helpful_reviews_python(limit):
    docs = sorted(_all_reviews(), key=lambda d: d.get("helpful_count", 0), reverse=True)
    return [
        {
            "show_title": d.get("show_title", ""),
            "username": d.get("username", ""),
            "text": d.get("text", "")[:120],
            "helpful_count": d.get("helpful_count", 0),
            "tags": d.get("tags", []),
        }
        for d in docs[:limit]
    ]


# ---------------------------------------------------------------------------
# Public functions — MongoDB pipeline or Python fallback
# ---------------------------------------------------------------------------

def most_reviewed_shows(limit=10):
    """Top shows by review count.

    MongoDB pipeline (runs on Atlas):
        [
          {"$group": {"_id": "$show_id", "show_title": {"$first": "$show_title"},
                      "review_count": {"$sum": 1}, "avg_helpful": {"$avg": "$helpful_count"}}},
          {"$sort": {"review_count": -1}},
          {"$limit": limit},
          {"$project": {"_id": 0, "show_id": "$_id", "show_title": 1,
                        "review_count": 1, "avg_helpful": {"$round": ["$avg_helpful", 1]}}},
        ]
    """
    if _supports_aggregation():
        pipeline = [
            {"$group": {"_id": "$show_id", "show_title": {"$first": "$show_title"},
                        "review_count": {"$sum": 1}, "avg_helpful": {"$avg": "$helpful_count"}}},
            {"$sort": {"review_count": -1}},
            {"$limit": limit},
            {"$project": {"_id": 0, "show_id": "$_id", "show_title": 1,
                          "review_count": 1, "avg_helpful": {"$round": ["$avg_helpful", 1]}}},
        ]
        return list(mdb.reviews_col.aggregate(pipeline))
    return _most_reviewed_shows_python(limit)


def top_tags(limit=15):
    """Most-used review tags.

    MongoDB pipeline (runs on Atlas):
        [
          {"$unwind": "$tags"},
          {"$group": {"_id": "$tags", "count": {"$sum": 1}}},
          {"$sort": {"count": -1}},
          {"$limit": limit},
          {"$project": {"_id": 0, "tag": "$_id", "count": 1}},
        ]
    """
    if _supports_aggregation():
        pipeline = [
            {"$unwind": "$tags"},
            {"$group": {"_id": "$tags", "count": {"$sum": 1}}},
            {"$sort": {"count": -1}},
            {"$limit": limit},
            {"$project": {"_id": 0, "tag": "$_id", "count": 1}},
        ]
        return list(mdb.reviews_col.aggregate(pipeline))
    return _top_tags_python(limit)


def review_activity_by_genre(limit=10):
    """Number of reviews and unique reviewers per genre.

    MongoDB pipeline (runs on Atlas):
        [
          {"$group": {"_id": "$show_genre", "review_count": {"$sum": 1},
                      "unique_reviewers": {"$addToSet": "$username"}}},
          {"$sort": {"review_count": -1}},
          {"$limit": limit},
          {"$project": {"_id": 0, "genre": "$_id", "review_count": 1,
                        "unique_reviewer_count": {"$size": "$unique_reviewers"}}},
        ]
    """
    if _supports_aggregation():
        pipeline = [
            {"$group": {"_id": "$show_genre", "review_count": {"$sum": 1},
                        "unique_reviewers": {"$addToSet": "$username"}}},
            {"$sort": {"review_count": -1}},
            {"$limit": limit},
            {"$project": {"_id": 0, "genre": "$_id", "review_count": 1,
                          "unique_reviewer_count": {"$size": "$unique_reviewers"}}},
        ]
        return list(mdb.reviews_col.aggregate(pipeline))
    return _review_activity_by_genre_python(limit)


def most_helpful_reviews(limit=5):
    """Reviews with the highest helpful_count.

    MongoDB pipeline (runs on Atlas):
        [
          {"$sort": {"helpful_count": -1}},
          {"$limit": limit},
          {"$project": {"_id": 0, "show_title": 1, "username": 1,
                        "text": {"$substr": ["$text", 0, 120]},
                        "helpful_count": 1, "tags": 1}},
        ]
    """
    if _supports_aggregation():
        pipeline = [
            {"$sort": {"helpful_count": -1}},
            {"$limit": limit},
            {"$project": {"_id": 0, "show_title": 1, "username": 1,
                          "text": {"$substr": ["$text", 0, 120]},
                          "helpful_count": 1, "tags": 1}},
        ]
        return list(mdb.reviews_col.aggregate(pipeline))
    return _most_helpful_reviews_python(limit)


def avg_rating_by_genre():
    """Average watchlist rating per genre — runs entirely in SQL (Peewee ORM).

    SQL equivalent:
        SELECT s.genre, AVG(w.rating) AS avg_rating, COUNT(*) AS rated_entries
        FROM shows s JOIN watch_entries w ON w.show_id = s.id
        WHERE w.rating IS NOT NULL
        GROUP BY s.genre
        ORDER BY avg_rating DESC;
    """
    genres = sdb.get_genres()
    results = []
    for genre in genres:
        shows = sdb.get_shows(genre=genre)
        ratings = []
        for show in shows:
            entries = (
                sdb.WatchEntry.select()
                .where(
                    (sdb.WatchEntry.show_id == show["id"])
                    & sdb.WatchEntry.rating.is_null(False)
                )
            )
            ratings.extend(e.rating for e in entries)
        if ratings:
            results.append({
                "genre": genre,
                "avg_rating": round(sum(ratings) / len(ratings), 2),
                "rated_entries": len(ratings),
            })
    results.sort(key=lambda x: x["avg_rating"], reverse=True)
    return results


def run_all():
    """Print all analytics results (requires a seeded database)."""
    import json
    print("=== Most Reviewed Shows ===")
    print(json.dumps(most_reviewed_shows(), indent=2))
    print("\n=== Top Tags ===")
    print(json.dumps(top_tags(), indent=2))
    print("\n=== Review Activity by Genre ===")
    print(json.dumps(review_activity_by_genre(), indent=2))
    print("\n=== Most Helpful Reviews ===")
    print(json.dumps(most_helpful_reviews(), indent=2))
    print("\n=== Avg Rating by Genre (SQL) ===")
    print(json.dumps(avg_rating_by_genre(), indent=2))


if __name__ == "__main__":
    sdb.initialize("flixdb.db")
    mdb.initialize()
    run_all()
    sdb.close_connection()
    mdb.close_connection()
