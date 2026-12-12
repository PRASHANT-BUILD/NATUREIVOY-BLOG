from contextlib import contextmanager
from datetime import datetime, timezone
from email.utils import format_datetime
from functools import wraps
import math
import os
import re
import secrets
import sqlite3
from xml.sax.saxutils import escape

from dotenv import load_dotenv
from flask import (
    Flask,
    Response,
    abort,
    flash,
    redirect,
    render_template,
    request,
    session,
    url_for,
)

load_dotenv()

APP_VERSION = "1.4.0"
BASE_DIR = os.path.abspath(os.path.dirname(__file__))
DATABASE = os.path.join(BASE_DIR, "blog.db")
DEFAULT_CATEGORIES = ["News", "Technology", "Education", "Science", "Lifestyle"]
OTHERS_CATEGORY_NAME = "Others"
OTHERS_CATEGORY_SLUG = "others"
POSTS_PER_PAGE = 9

app = Flask(__name__)

secret_key = os.getenv("SECRET_KEY")
admin_username_env = os.getenv("ADMIN_USERNAME")
admin_password_env = os.getenv("ADMIN_PASSWORD")

if not secret_key:
    raise RuntimeError("Set SECRET_KEY in your .env file.")

if not admin_username_env or not admin_password_env:
    raise RuntimeError("Set ADMIN_USERNAME and ADMIN_PASSWORD in .env.")

ADMIN_USERNAME: str = admin_username_env
ADMIN_PASSWORD: str = admin_password_env

app.config["SECRET_KEY"] = secret_key
app.config["SESSION_COOKIE_HTTPONLY"] = True
app.config["SESSION_COOKIE_SAMESITE"] = "Lax"
app.config["SESSION_COOKIE_SECURE"] = (
    os.getenv("SESSION_COOKIE_SECURE", "").lower() in ("1", "true", "yes")
)


@contextmanager
def get_db():
    conn = sqlite3.connect(DATABASE)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def slugify(text):
    return re.sub(r"[^a-z0-9]+", "-", (text or "").lower()).strip("-")


def reading_time_minutes(text):
    words = len((text or "").split())
    return max(1, math.ceil(words / 200))


def paginate_items(items, page, per_page=POSTS_PER_PAGE):
    total_items = len(items)
    total_pages = max(1, math.ceil(total_items / per_page))
    current_page = min(max(1, page), total_pages)
    start = (current_page - 1) * per_page
    end = start + per_page
    return items[start:end], current_page, total_pages, total_items


def get_other_posts(db):
    default_slugs = {slugify(name) for name in DEFAULT_CATEGORIES}
    all_posts = db.execute(
        """
        SELECT * FROM posts
        ORDER BY featured DESC, created_at DESC
        """
    ).fetchall()
    return [
        post
        for post in all_posts
        if (slugify(post["category"]) or "general") not in default_slugs
    ]


def get_all_categories(db):
    rows = db.execute(
        """
        SELECT category, COUNT(*) AS total
        FROM posts
        GROUP BY category
        """
    ).fetchall()

    counts_by_slug = {}
    names_by_slug = {}
    default_slug_set = set()

    for default_name in DEFAULT_CATEGORIES:
        s = slugify(default_name)
        counts_by_slug[s] = 0
        names_by_slug[s] = default_name
        default_slug_set.add(s)

    others_count = 0

    for row in rows:
        s = slugify(row["category"]) or "general"
        if s in default_slug_set:
            counts_by_slug[s] += row["total"]
        else:
            others_count += row["total"]

    ordered = []
    for default_name in DEFAULT_CATEGORIES:
        s = slugify(default_name)
        ordered.append(
            {
                "category": names_by_slug[s],
                "total": counts_by_slug[s],
                "slug": s,
            }
        )

    ordered.append(
        {
            "category": OTHERS_CATEGORY_NAME,
            "total": others_count,
            "slug": OTHERS_CATEGORY_SLUG,
        }
    )

    return ordered


def init_db():
    with get_db() as db:
        db.execute(
            """
            CREATE TABLE IF NOT EXISTS posts (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                title TEXT NOT NULL,
                slug TEXT UNIQUE NOT NULL,
                excerpt TEXT NOT NULL,
                content TEXT NOT NULL,
                category TEXT NOT NULL,
                image_url TEXT,
                author TEXT DEFAULT 'NATUREIVOY',
                featured INTEGER DEFAULT 0,
                created_at TEXT NOT NULL
            )
            """
        )

        db.execute(
            """
            CREATE TABLE IF NOT EXISTS messages (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                email TEXT NOT NULL,
                subject TEXT NOT NULL,
                message TEXT NOT NULL,
                is_read INTEGER DEFAULT 0,
                created_at TEXT NOT NULL
            )
            """
        )

        msg_cols = {
            row["name"] for row in db.execute("PRAGMA table_info(messages)").fetchall()
        }
        if "is_read" not in msg_cols:
            db.execute("ALTER TABLE messages ADD COLUMN is_read INTEGER DEFAULT 0")

        count = db.execute("SELECT COUNT(*) FROM posts").fetchone()[0]

        if count == 0:
            samples = [
                (
                    "The Future of Artificial Intelligence",
                    "the-future-of-artificial-intelligence",
                    "Discover how artificial intelligence is transforming "
                    "the world and creating new opportunities.",
                    "Artificial intelligence is changing how we work, learn "
                    "and communicate. From intelligent assistants to "
                    "advanced machine learning, AI is becoming an important "
                    "part of modern life.\n\nThe future will depend on how "
                    "responsibly we develop and use these technologies.",
                    "Technology",
                    "https://images.unsplash.com/photo-1677442136019-21780ecad995",
                    1,
                ),
                (
                    "The Power of Continuous Learning",
                    "the-power-of-continuous-learning",
                    "Small steps toward learning can create meaningful "
                    "changes in your life.",
                    "Learning is a lifelong process. Every new skill, "
                    "experience and challenge gives us an opportunity to "
                    "grow.\n\nStay curious, keep practicing and never stop "
                    "exploring new ideas.",
                    "Education",
                    "https://images.unsplash.com/photo-1455390582262-044cdead277a",
                    0,
                ),
                (
                    "Weekly Dispatch: Building Calm, Resilient Software",
                    "weekly-dispatch-building-calm-resilient-software",
                    "Notes on sustainable engineering habits, clear documentation, "
                    "and thoughtful product launches.",
                    "Shipping reliable software does not require constant urgency. "
                    "Small, well-tested increments keep codebases maintainable "
                    "and teams focused.\n\nEach release should solve real problems "
                    "without adding unnecessary complexity.",
                    "News",
                    "https://images.unsplash.com/photo-1504711434969-e33886168f5c",
                    0,
                ),
            ]

            for post in samples:
                db.execute(
                    """
                    INSERT INTO posts
                    (title, slug, excerpt, content, category,
                     image_url, featured, created_at)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (*post, datetime.now(timezone.utc).isoformat()),
                )


def make_slug(title):
    base = slugify(title) or "article"
    candidate = base
    counter = 1

    with get_db() as db:
        while db.execute(
            "SELECT id FROM posts WHERE slug = ?", (candidate,)
        ).fetchone():
            candidate = f"{base}-{counter}"
            counter += 1

    return candidate


def csrf_token():
    if "_csrf_token" not in session:
        session["_csrf_token"] = secrets.token_urlsafe(32)
    return session["_csrf_token"]


app.jinja_env.globals["csrf_token"] = csrf_token
app.jinja_env.globals["slugify"] = slugify
app.jinja_env.globals["reading_time_minutes"] = reading_time_minutes


@app.before_request
def protect_forms():
    if request.method == "POST":
        token = request.form.get("_csrf_token")
        expected = session.get("_csrf_token")

        if not token or not expected or not secrets.compare_digest(
            token, expected
        ):
            abort(400, description="Invalid form security token.")


def admin_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if not session.get("admin"):
            flash("Please log in to continue.", "error")
            return redirect(url_for("login"))
        return view(*args, **kwargs)

    return wrapped


@app.context_processor
def global_data():
    with get_db() as db:
        category_items = get_all_categories(db)

    return {
        "categories": category_items,
        "site_name": "NATUREIVOY BLOG",
        "app_version": APP_VERSION,
    }


@app.route("/")
def index():
    search = request.args.get("q", "").strip()
    category = request.args.get("category", "").strip()
    page = request.args.get("page", 1, type=int)

    query = "SELECT * FROM posts WHERE 1=1"
    params = []

    if search:
        query += " AND (title LIKE ? OR excerpt LIKE ? OR content LIKE ?)"
        term = f"%{search}%"
        params.extend([term, term, term])

    if category:
        query += " AND LOWER(category) = LOWER(?)"
        params.append(category)

    query += " ORDER BY featured DESC, created_at DESC"

    with get_db() as db:
        all_posts = db.execute(query, params).fetchall()
        featured = db.execute(
            """
            SELECT * FROM posts
            WHERE featured = 1
            ORDER BY created_at DESC
            LIMIT 1
            """
        ).fetchone()

    posts, current_page, total_pages, total_posts = paginate_items(all_posts, page)

    return render_template(
        "index.html",
        posts=posts,
        featured=featured,
        search=search,
        selected_category=category,
        page=current_page,
        total_pages=total_pages,
        total_posts=total_posts,
    )


@app.route("/category/<category_slug>")
def category_page(category_slug):
    clean_slug = slugify(category_slug)
    if not clean_slug:
        abort(404)

    page = request.args.get("page", 1, type=int)

    with get_db() as db:
        all_categories = get_all_categories(db)
        matched_category = None

        for item in all_categories:
            if item["slug"] == clean_slug:
                matched_category = item["category"]
                break

        if not matched_category:
            abort(404)

        if clean_slug == OTHERS_CATEGORY_SLUG:
            all_posts = get_other_posts(db)
        else:
            all_posts = db.execute(
                """
                SELECT * FROM posts
                WHERE LOWER(category) = LOWER(?)
                ORDER BY featured DESC, created_at DESC
                """,
                (matched_category,),
            ).fetchall()

    posts, current_page, total_pages, total_posts = paginate_items(all_posts, page)

    return render_template(
        "category.html",
        category_name=matched_category,
        category_slug=clean_slug,
        posts=posts,
        page=current_page,
        total_pages=total_pages,
        total_posts=total_posts,
    )


@app.route("/post/<slug>")
def post_detail(slug):
    with get_db() as db:
        post = db.execute(
            "SELECT * FROM posts WHERE slug = ?", (slug,)
        ).fetchone()

        if not post:
            abort(404)

        related = db.execute(
            """
            SELECT * FROM posts
            WHERE category = ? AND id != ?
            ORDER BY created_at DESC LIMIT 3
            """,
            (post["category"], post["id"]),
        ).fetchall()

    return render_template("post.html", post=post, related=related)


@app.route("/robots.txt")
def robots_txt():
    lines = [
        "User-agent: *",
        "Allow: /",
        "Disallow: /admin",
        "Disallow: /login",
        f"Sitemap: {url_for('sitemap_xml', _external=True)}",
    ]
    return Response("\n".join(lines) + "\n", mimetype="text/plain")


@app.route("/sitemap.xml")
def sitemap_xml():
    static_endpoints = [
        "index",
        "about",
        "contact",
        "privacy_policy",
        "cookie_policy",
        "terms",
        "disclaimer",
        "copyright_policy",
        "content_removal",
    ]
    urls = []

    for endpoint in static_endpoints:
        urls.append(
            {
                "loc": url_for(endpoint, _external=True),
                "lastmod": None,
                "priority": "1.0" if endpoint == "index" else "0.6",
            }
        )

    with get_db() as db:
        categories = get_all_categories(db)
        posts = db.execute(
            "SELECT slug, created_at FROM posts ORDER BY created_at DESC"
        ).fetchall()

    for item in categories:
        urls.append(
            {
                "loc": url_for(
                    "category_page", category_slug=item["slug"], _external=True
                ),
                "lastmod": None,
                "priority": "0.7",
            }
        )

    for post in posts:
        urls.append(
            {
                "loc": url_for("post_detail", slug=post["slug"], _external=True),
                "lastmod": (post["created_at"] or "")[:10] or None,
                "priority": "0.8",
            }
        )

    xml_items = [
        '<?xml version="1.0" encoding="UTF-8"?>',
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">',
    ]
    for entry in urls:
        xml_items.append("  <url>")
        xml_items.append(f"    <loc>{escape(entry['loc'])}</loc>")
        if entry["lastmod"]:
            xml_items.append(f"    <lastmod>{escape(entry['lastmod'])}</lastmod>")
        xml_items.append(f"    <priority>{entry['priority']}</priority>")
        xml_items.append("  </url>")
    xml_items.append("</urlset>")

    return Response("\n".join(xml_items), mimetype="application/xml")


@app.route("/feed.xml")
def rss_feed():
    with get_db() as db:
        posts = db.execute(
            """
            SELECT title, slug, excerpt, category, author, created_at
            FROM posts
            ORDER BY created_at DESC
            LIMIT 20
            """
        ).fetchall()

    items_xml = []
    for post in posts:
        link = url_for("post_detail", slug=post["slug"], _external=True)
        try:
            dt = datetime.fromisoformat(post["created_at"])
            if dt.tzinfo is None:
                dt = dt.replace(tzinfo=timezone.utc)
        except ValueError:
            dt = datetime.now(timezone.utc)

        pub_date = format_datetime(dt)
        items_xml.extend(
            [
                "    <item>",
                f"      <title>{escape(post['title'])}</title>",
                f"      <link>{escape(link)}</link>",
                f"      <guid isPermaLink=\"true\">{escape(link)}</guid>",
                f"      <category>{escape(post['category'])}</category>",
                f"      <description>{escape(post['excerpt'])}</description>",
                f"      <pubDate>{escape(pub_date)}</pubDate>",
                "    </item>",
            ]
        )

    feed_xml = "\n".join(
        [
            '<?xml version="1.0" encoding="UTF-8"?>',
            '<rss version="2.0">',
            "  <channel>",
            "    <title>NATUREIVOY BLOG</title>",
            f"    <link>{escape(url_for('index', _external=True))}</link>",
            "    <description>Ideas, knowledge, technology, and inspiration.</description>",
            "    <language>en</language>",
            *items_xml,
            "  </channel>",
            "</rss>",
        ]
    )
    return Response(feed_xml, mimetype="application/rss+xml")


@app.route("/about")
def about():
    return render_template("about.html")


@app.route("/contact", methods=["GET", "POST"])
def contact():
    draft = {"name": "", "email": "", "subject": "", "message": ""}

    if request.method == "POST":
        draft["name"] = request.form.get("name", "").strip()
        draft["email"] = request.form.get("email", "").strip()
        draft["subject"] = request.form.get("subject", "").strip()
        draft["message"] = request.form.get("message", "").strip()
        consent = request.form.get("consent")

        if not all([draft["name"], draft["email"], draft["subject"], draft["message"]]):
            flash("Please complete all required fields.", "error")
            return render_template("contact.html", draft=draft)

        if not consent:
            flash("Please confirm privacy consent before sending your message.", "error")
            return render_template("contact.html", draft=draft)

        with get_db() as db:
            db.execute(
                """
                INSERT INTO messages (name, email, subject, message, is_read, created_at)
                VALUES (?, ?, ?, ?, 0, ?)
                """,
                (
                    draft["name"],
                    draft["email"],
                    draft["subject"],
                    draft["message"],
                    datetime.now(timezone.utc).isoformat(),
                ),
            )

        flash("Your message has been sent.", "success")
        return redirect(url_for("contact"))

    return render_template("contact.html", draft=draft)


@app.route("/privacy-policy")
def privacy_policy():
    return render_template("privacy.html")


@app.route("/cookie-policy")
def cookie_policy():
    return render_template("cookies.html")


@app.route("/terms")
def terms():
    return render_template("terms.html")


@app.route("/disclaimer")
def disclaimer():
    return render_template("disclaimer.html")


@app.route("/copyright")
def copyright_policy():
    return render_template("copyright.html")


@app.route("/content-removal")
def content_removal():
    return render_template("content_removal.html")


@app.route("/login", methods=["GET", "POST"])
def login():
    if session.get("admin") and request.method == "GET":
        return redirect(url_for("admin"))

    if request.method == "POST":
        username = request.form.get("username", "")
        password = request.form.get("password", "")

        if secrets.compare_digest(username, ADMIN_USERNAME) and secrets.compare_digest(
            password, ADMIN_PASSWORD
        ):
            session.clear()
            session["admin"] = True
            flash("Welcome to your dashboard!", "success")
            return redirect(url_for("admin"))

        flash("Invalid username or password.", "error")

    return render_template("login.html")


@app.route("/logout", methods=["POST"])
@admin_required
def logout():
    session.clear()
    flash("You have been logged out.", "success")
    return redirect(url_for("index"))


@app.route("/admin")
@admin_required
def admin():
    with get_db() as db:
        posts = db.execute(
            """
            SELECT * FROM posts ORDER BY created_at DESC
            """
        ).fetchall()
        messages = db.execute(
            """
            SELECT * FROM messages ORDER BY created_at DESC
            """
        ).fetchall()

    return render_template("admin.html", posts=posts, messages=messages)


@app.route("/admin/messages/<int:message_id>/toggle-read", methods=["POST"])
@admin_required
def toggle_message_read(message_id):
    with get_db() as db:
        msg = db.execute(
            "SELECT is_read FROM messages WHERE id = ?", (message_id,)
        ).fetchone()
        if not msg:
            abort(404)
        next_state = 0 if msg["is_read"] else 1
        db.execute(
            "UPDATE messages SET is_read = ? WHERE id = ?", (next_state, message_id)
        )

    flash("Message status updated.", "success")
    return redirect(url_for("admin"))


@app.route("/admin/messages/<int:message_id>/delete", methods=["POST"])
@admin_required
def delete_message(message_id):
    with get_db() as db:
        db.execute("DELETE FROM messages WHERE id = ?", (message_id,))

    flash("Message deleted.", "success")
    return redirect(url_for("admin"))


@app.route("/admin/new", methods=["GET", "POST"])
@admin_required
def new_post():
    if request.method == "POST":
        title = request.form.get("title", "").strip()
        excerpt = request.form.get("excerpt", "").strip()
        content = request.form.get("content", "").strip()
        category = request.form.get("category", "").strip()
        image_url = request.form.get("image_url", "").strip()
        featured = 1 if request.form.get("featured") == "on" else 0

        if not all([title, excerpt, content, category]):
            flash("Please fill in all required fields.", "error")
            return render_template("post_form.html", post=None)

        if image_url and not image_url.startswith(("https://", "http://")):
            flash("Image URL must start with http:// or https://.", "error")
            return render_template("post_form.html", post=None)

        with get_db() as db:
            db.execute(
                """
                INSERT INTO posts
                (title, slug, excerpt, content, category,
                 image_url, featured, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    title,
                    make_slug(title),
                    excerpt,
                    content,
                    category,
                    image_url,
                    featured,
                    datetime.now(timezone.utc).isoformat(),
                ),
            )

        flash("Article published successfully!", "success")
        return redirect(url_for("admin"))

    return render_template("post_form.html", post=None)


@app.route("/admin/edit/<int:post_id>", methods=["GET", "POST"])
@admin_required
def edit_post(post_id):
    with get_db() as db:
        post = db.execute(
            "SELECT * FROM posts WHERE id = ?", (post_id,)
        ).fetchone()

    if not post:
        abort(404)

    if request.method == "POST":
        title = request.form.get("title", "").strip()
        excerpt = request.form.get("excerpt", "").strip()
        content = request.form.get("content", "").strip()
        category = request.form.get("category", "").strip()
        image_url = request.form.get("image_url", "").strip()
        featured = 1 if request.form.get("featured") == "on" else 0

        if not all([title, excerpt, content, category]):
            flash("Please fill in all required fields.", "error")
            return render_template("post_form.html", post=post)

        if image_url and not image_url.startswith(("https://", "http://")):
            flash("Image URL must start with http:// or https://.", "error")
            return render_template("post_form.html", post=post)

        with get_db() as db:
            db.execute(
                """
                UPDATE posts
                SET title=?, excerpt=?, content=?, category=?,
                    image_url=?, featured=?
                WHERE id=?
                """,
                (title, excerpt, content, category, image_url, featured, post_id),
            )

        flash("Article updated successfully!", "success")
        return redirect(url_for("admin"))

    return render_template("post_form.html", post=post)


@app.route("/admin/delete/<int:post_id>", methods=["POST"])
@admin_required
def delete_post(post_id):
    with get_db() as db:
        db.execute("DELETE FROM posts WHERE id = ?", (post_id,))

    flash("Article deleted.", "success")
    return redirect(url_for("admin"))


@app.errorhandler(404)
def not_found(error):
    return render_template("404.html"), 404


@app.errorhandler(400)
def bad_request(error):
    return render_template("404.html", message="Invalid request."), 400


init_db()

if __name__ == "__main__":
    app.run(debug=True)