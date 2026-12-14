"""FlixDB — Flask application entry point.

Routes:
  GET  /                 Browse and search shows
  GET  /show/<id>        Show detail + reviews
  POST /show/<id>/review Add a review
  POST /show/<id>/helpful/<rid>  Mark a review helpful
  GET  /watchlist        Personal watchlist (username from session)
  POST /watchlist/add    Add/update a watchlist entry
  POST /watchlist/remove/<eid>  Remove from watchlist
  GET  /set-user         Form to set your username
  POST /set-user         Save username to session
  GET  /analytics        Analytics dashboard
  GET  /admin/add        Form to add a new show
  POST /admin/add        Create a new show
  GET  /health           Health check
"""
import os
import secrets

from flask import Flask, flash, redirect, render_template, request, session, url_for

import analytics
import mongo_database as mdb
import sql_database as sdb

# ---------------------------------------------------------------------------
# App setup
# ---------------------------------------------------------------------------

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", secrets.token_hex(16))
app.jinja_env.globals["enumerate"] = enumerate

SQL_DB = os.environ.get("SQL_DATABASE", "flixdb.db")

sdb.initialize(SQL_DB)
mdb.setup_database()


def error_page(message, status=400):
    return message, status, {"Content-Type": "text/plain; charset=utf-8"}


def _current_user():
    return session.get("username", "")


# ---------------------------------------------------------------------------
# Show browsing
# ---------------------------------------------------------------------------

@app.route("/", methods=["GET"])
@app.route("/list", methods=["GET"])
def get_list():
    search = (request.args.get("search") or "").strip()
    genre = (request.args.get("genre") or "").strip()
    show_type = (request.args.get("show_type") or "").strip()
    shows = sdb.get_shows(
        search=search or None,
        genre=genre or None,
        show_type=show_type or None,
    )
    genres = sdb.get_genres()
    return render_template(
        "index.html",
        shows=shows,
        genres=genres,
        search=search,
        selected_genre=genre,
        selected_type=show_type,
        username=_current_user(),
    )


@app.route("/show/<show_id>", methods=["GET"])
def get_show(show_id):
    try:
        show = sdb.get_show(show_id)
    except (ValueError, TypeError):
        return error_page("Invalid show id.", 400)
    if show is None:
        return error_page("Show not found.", 404)

    reviews = mdb.get_reviews(show_id=show_id)
    review_count = mdb.get_review_count(show_id)
    username = _current_user()
    watch_entry = sdb.get_watch_entry(show_id, username) if username else None

    return render_template(
        "show.html",
        show=show,
        reviews=reviews,
        review_count=review_count,
        watch_entry=watch_entry,
        username=username,
        statuses=sorted(sdb.VALID_STATUSES),
    )


# ---------------------------------------------------------------------------
# Reviews
# ---------------------------------------------------------------------------

@app.route("/show/<show_id>/review", methods=["POST"])
def post_review(show_id):
    username = _current_user()
    if not username:
        flash("Please set your username before writing a review.", "warning")
        return redirect(url_for("get_set_user", next=request.referrer))

    show = sdb.get_show(show_id)
    if show is None:
        return error_page("Show not found.", 404)

    try:
        mdb.create_review({
            "show_id": int(show_id),
            "show_title": show["title"],
            "show_genre": show["genre"],
            "username": username,
            "text": request.form.get("text", ""),
            "tags": request.form.get("tags", ""),
        })
        flash("Review added!", "success")
    except ValueError as e:
        flash(f"Error: {e}", "danger")

    return redirect(url_for("get_show", show_id=show_id))


@app.route("/show/<show_id>/helpful/<review_id>", methods=["POST"])
def post_helpful(show_id, review_id):
    try:
        mdb.mark_helpful(review_id)
    except (ValueError, mdb.NotFoundError) as e:
        flash(f"Error: {e}", "danger")
    return redirect(url_for("get_show", show_id=show_id))


# ---------------------------------------------------------------------------
# Watchlist
# ---------------------------------------------------------------------------

@app.route("/watchlist", methods=["GET"])
def get_watchlist():
    username = _current_user()
    if not username:
        return redirect(url_for("get_set_user", next="/watchlist"))
    entries = sdb.get_watchlist(username)
    stats = sdb.get_watchlist_stats(username)
    return render_template(
        "watchlist.html",
        entries=entries,
        stats=stats,
        username=username,
        statuses=sorted(sdb.VALID_STATUSES),
    )


@app.route("/watchlist/add", methods=["POST"])
def post_watchlist_add():
    username = _current_user()
    if not username:
        return redirect(url_for("get_set_user"))
    show_id = request.form.get("show_id", "")
    try:
        sdb.add_to_watchlist(show_id, {
            "username": username,
            "status": request.form.get("status", "planned"),
            "rating": request.form.get("rating") or None,
            "notes": request.form.get("notes", ""),
        })
        flash("Watchlist updated!", "success")
    except (ValueError, LookupError) as e:
        flash(f"Error: {e}", "danger")
    return redirect(url_for("get_show", show_id=show_id))


@app.route("/watchlist/remove/<entry_id>", methods=["POST"])
def post_watchlist_remove(entry_id):
    try:
        sdb.remove_from_watchlist(entry_id)
        flash("Removed from watchlist.", "info")
    except (ValueError, TypeError) as e:
        flash(f"Error: {e}", "danger")
    return redirect(url_for("get_watchlist"))


# ---------------------------------------------------------------------------
# User session
# ---------------------------------------------------------------------------

@app.route("/set-user", methods=["GET"])
def get_set_user():
    next_url = request.args.get("next", "/")
    return render_template("set_user.html", next_url=next_url, username=_current_user())


@app.route("/set-user", methods=["POST"])
def post_set_user():
    username = (request.form.get("username") or "").strip()
    next_url = request.form.get("next_url", "/")
    if not username:
        flash("Username cannot be empty.", "danger")
        return redirect(url_for("get_set_user", next=next_url))
    session["username"] = username
    flash(f"Welcome, {username}!", "success")
    return redirect(next_url)


# ---------------------------------------------------------------------------
# Analytics
# ---------------------------------------------------------------------------

@app.route("/analytics", methods=["GET"])
def get_analytics():
    top_reviewed = analytics.most_reviewed_shows(limit=8)
    tags = analytics.top_tags(limit=12)
    by_genre = analytics.review_activity_by_genre(limit=8)
    helpful = analytics.most_helpful_reviews(limit=5)
    sql_ratings = analytics.avg_rating_by_genre()
    return render_template(
        "analytics.html",
        top_reviewed=top_reviewed,
        tags=tags,
        by_genre=by_genre,
        helpful=helpful,
        sql_ratings=sql_ratings,
        username=_current_user(),
    )


# ---------------------------------------------------------------------------
# Admin: add show
# ---------------------------------------------------------------------------

@app.route("/admin/add", methods=["GET"])
def get_add_show():
    return render_template("add_show.html", username=_current_user())


@app.route("/admin/add", methods=["POST"])
def post_add_show():
    try:
        show_id = sdb.create_show(dict(request.form))
        flash(f"Show added (id={show_id}).", "success")
        return redirect(url_for("get_show", show_id=show_id))
    except ValueError as e:
        flash(f"Error: {e}", "danger")
        return redirect(url_for("get_add_show"))


# ---------------------------------------------------------------------------
# Health check
# ---------------------------------------------------------------------------

@app.route("/health", methods=["GET"])
def health():
    try:
        sdb.get_shows()
        mdb.reviews_col.count_documents({})
        return error_page("ok", 200)
    except Exception as e:
        return error_page(f"unhealthy: {e}", 500)
