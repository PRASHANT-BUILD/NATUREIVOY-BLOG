from contextlib import contextmanager
import csv
from datetime import datetime, timezone
from email.utils import format_datetime
from functools import wraps
import hashlib
import hmac
import html
import io
import json
import math
import os
import re
import secrets
import sqlite3
import tempfile
import time
from typing import Any
from xml.sax.saxutils import escape

from dotenv import load_dotenv
from flask import (
    Flask,
    Response,
    abort,
    after_this_request,
    flash,
    jsonify,
    redirect,
    render_template,
    request,
    send_file,
    session,
    url_for,
)
from markupsafe import Markup
from werkzeug.middleware.proxy_fix import ProxyFix
from werkzeug.utils import secure_filename

Image: Any = None
ImageDraw: Any = None
ImageFont: Any = None
ImageOps: Any = None

try:
    from PIL import Image as _Image, ImageDraw as _ImageDraw, ImageFont as _ImageFont, ImageOps as _ImageOps

    Image = _Image
    ImageDraw = _ImageDraw
    ImageFont = _ImageFont
    ImageOps = _ImageOps
    HAS_PIL = True
except ImportError:
    HAS_PIL = False

load_dotenv()

APP_VERSION = "2.0.0"
BASE_DIR = os.path.abspath(os.path.dirname(__file__))
DATA_DIR = os.path.abspath(os.getenv("DATA_DIR", BASE_DIR))
os.makedirs(DATA_DIR, exist_ok=True)

DATABASE = os.path.join(DATA_DIR, "blog.db")
UPLOAD_FOLDER = os.path.join(BASE_DIR, "static", "uploads")
ALLOWED_IMAGE_EXTENSIONS = {"png", "jpg", "jpeg", "webp", "gif"}
MAX_UPLOAD_BYTES = 5 * 1024 * 1024
MAX_IMAGE_WIDTH = 1600

DEFAULT_CATEGORIES = ["News", "Technology", "Education", "Science", "Lifestyle"]
OTHERS_CATEGORY_NAME = "Others"
OTHERS_CATEGORY_SLUG = "others"
DEFAULT_SERIES_NAME = "Weekend Reading Stack"
DEFAULT_SERIES_SLUG = "weekend-reading-stack"
POSTS_PER_PAGE = 9

AUTHOR_BIO_NAME = os.getenv("AUTHOR_BIO_NAME", "NATUREIVOY Editorial")
AUTHOR_BIO_TEXT = os.getenv(
    "AUTHOR_BIO_TEXT",
    "Writing thoughtful essays on technology, nature, calm systems, and lifelong learning.",
)
AUTHOR_SOCIAL_GITHUB = os.getenv("AUTHOR_SOCIAL_GITHUB", "https://github.com")
AUTHOR_SOCIAL_X = os.getenv("AUTHOR_SOCIAL_X", "https://x.com")
AUTHOR_SOCIAL_LINKEDIN = os.getenv("AUTHOR_SOCIAL_LINKEDIN", "https://linkedin.com")

MAX_LOGIN_ATTEMPTS = 5
LOGIN_LOCKOUT_SECONDS = 300
_FAILED_LOGINS = {}

os.makedirs(UPLOAD_FOLDER, exist_ok=True)

app = Flask(__name__)
app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_proto=1, x_host=1, x_prefix=1)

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
app.config["MAX_CONTENT_LENGTH"] = MAX_UPLOAD_BYTES
app.config["SESSION_COOKIE_HTTPONLY"] = True
app.config["SESSION_COOKIE_SAMESITE"] = "Lax"
app.config["SESSION_COOKIE_SECURE"] = (
    os.getenv("SESSION_COOKIE_SECURE", "").lower() in ("1", "true", "yes")
)


def _client_ip():
    return request.remote_addr or "unknown"


def _is_login_locked(ip_addr):
    entry = _FAILED_LOGINS.get(ip_addr)
    if not entry:
        return False
    attempts, locked_until = entry
    if locked_until and time.time() < locked_until:
        return True
    if locked_until and time.time() >= locked_until:
        _FAILED_LOGINS.pop(ip_addr, None)
    return False


def _record_failed_login(ip_addr):
    attempts, _ = _FAILED_LOGINS.get(ip_addr, (0, 0.0))
    attempts += 1
    locked_until = (
        time.time() + LOGIN_LOCKOUT_SECONDS
        if attempts >= MAX_LOGIN_ATTEMPTS
        else 0.0
    )
    _FAILED_LOGINS[ip_addr] = (attempts, locked_until)


def _clear_failed_logins(ip_addr):
    _FAILED_LOGINS.pop(ip_addr, None)


def make_unsubscribe_token(email):
    normalized = (email or "").strip().lower()
    return hmac.new(
        app.config["SECRET_KEY"].encode("utf-8"),
        normalized.encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()[:32]


def verify_unsubscribe_token(email, token):
    if not email or not token:
        return False
    expected = make_unsubscribe_token(email)
    return hmac.compare_digest(expected, token.strip())


@contextmanager
def get_db():
    conn = sqlite3.connect(DATABASE, timeout=15)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    conn.execute("PRAGMA journal_mode = WAL")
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


def is_valid_email(value):
    return bool(re.match(r"^[^@\s]+@[^@\s]+\.[^@\s]+$", (value or "").strip()))


def normalize_tags(raw_tags):
    if not raw_tags:
        return ""
    seen = []
    seen_slugs = set()
    for part in re.split(r"[,\n]+", str(raw_tags)):
        clean = " ".join(part.strip().lstrip("#").split())
        s = slugify(clean)
        if clean and s and s not in seen_slugs:
            seen_slugs.add(s)
            seen.append(clean)
    return ", ".join(seen)


def parse_tags(raw_tags):
    normalized = normalize_tags(raw_tags)
    if not normalized:
        return []
    return [
        {"name": item, "slug": slugify(item)}
        for item in normalized.split(", ")
        if slugify(item)
    ]


def reading_time_minutes(text):
    words = len((text or "").split())
    return max(1, math.ceil(words / 200))


def _format_inline_markdown(escaped_text):
    formatted = re.sub(r"`([^`\n]+)`", r"<code>\1</code>", escaped_text)
    formatted = re.sub(r"\*\*([^*\n]+)\*\*", r"<strong>\1</strong>", formatted)
    formatted = re.sub(r"\*([^*\n]+)\*", r"<em>\1</em>", formatted)
    return formatted


def render_markdown(text):
    raw = (text or "").replace("\r\n", "\n").replace("\r", "\n").strip()
    if not raw:
        return Markup("")

    blocks = re.split(r"\n{2,}", raw)
    out = []

    for block in blocks:
        lines = block.split("\n")
        stripped_lines = [ln.strip() for ln in lines if ln.strip()]
        if not stripped_lines:
            continue

        if len(stripped_lines) == 1:
            single = stripped_lines[0]
            heading_match = re.match(r"^(#{1,3})\s+(.*)$", single)
            if heading_match:
                level = len(heading_match.group(1))
                tag = f"h{level + 1}"
                inner = _format_inline_markdown(html.escape(heading_match.group(2)))
                out.append(f"<{tag}>{inner}</{tag}>")
                continue

        if all(ln.startswith(">") for ln in stripped_lines):
            quote_lines = [
                _format_inline_markdown(html.escape(re.sub(r"^>\s?", "", ln)))
                for ln in stripped_lines
            ]
            out.append(f"<blockquote><p>{'<br>'.join(quote_lines)}</p></blockquote>")
            continue

        if all(re.match(r"^[-*+]\s+", ln) for ln in stripped_lines):
            items_html = "".join(
                f"<li>{_format_inline_markdown(html.escape(re.sub(r'^[-*+]\s+', '', ln)))}</li>"
                for ln in stripped_lines
            )
            out.append(f"<ul>{items_html}</ul>")
            continue

        if all(re.match(r"^\d+\.\s+", ln) for ln in stripped_lines):
            items_html = "".join(
                f"<li>{_format_inline_markdown(html.escape(re.sub(r'^\d+\.\s+', '', ln)))}</li>"
                for ln in stripped_lines
            )
            out.append(f"<ol>{items_html}</ol>")
            continue

        para_lines = [
            _format_inline_markdown(html.escape(ln)) for ln in stripped_lines
        ]
        out.append(f"<p>{'<br>'.join(para_lines)}</p>")

    return Markup("\n".join(out))


def save_uploaded_image(file_storage):
    if not file_storage or not file_storage.filename:
        return None, None

    safe_name = secure_filename(file_storage.filename)
    if "." not in safe_name:
        return None, "Uploaded image must have a valid file extension."

    ext = safe_name.rsplit(".", 1)[1].lower()
    if ext not in ALLOWED_IMAGE_EXTENSIONS:
        return None, "Only PNG, JPG, JPEG, WEBP, and GIF images are allowed."

    stamp = datetime.now(timezone.utc).strftime("%Y%m%d%H%M%S")
    rand_hex = secrets.token_hex(6)

    if HAS_PIL and ext != "gif" and Image is not None and ImageOps is not None:
        try:
            file_storage.stream.seek(0)
            with Image.open(file_storage.stream) as img:
                img = ImageOps.exif_transpose(img)
                if img.mode in ("RGBA", "LA") or (
                    img.mode == "P" and "transparency" in img.info
                ):
                    rgba = img.convert("RGBA")
                else:
                    rgba = img.convert("RGB")

                if rgba.width > MAX_IMAGE_WIDTH:
                    new_h = max(
                        1, int(round(rgba.height * (MAX_IMAGE_WIDTH / rgba.width)))
                    )
                    rgba = rgba.resize(
                        (MAX_IMAGE_WIDTH, new_h), Image.Resampling.LANCZOS
                    )

                webp_name = f"{stamp}_{rand_hex}.webp"
                target_path = os.path.join(UPLOAD_FOLDER, webp_name)
                rgba.save(target_path, format="WEBP", quality=82, method=6)
                return url_for("static", filename=f"uploads/{webp_name}"), None
        except Exception:
            file_storage.stream.seek(0)

    unique_name = f"{stamp}_{rand_hex}.{ext}"
    target_path = os.path.join(UPLOAD_FOLDER, unique_name)
    file_storage.save(target_path)
    return url_for("static", filename=f"uploads/{unique_name}"), None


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
        WHERE status = 'published'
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
        WHERE status = 'published'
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


def get_all_tags(db):
    rows = db.execute(
        "SELECT tags FROM posts WHERE status = 'published' AND tags != ''"
    ).fetchall()
    counts = {}
    names = {}
    for row in rows:
        for item in parse_tags(row["tags"]):
            s = item["slug"]
            counts[s] = counts.get(s, 0) + 1
            names.setdefault(s, item["name"])

    return [
        {"name": names[s], "slug": s, "total": counts[s]}
        for s in sorted(counts.keys())
    ]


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
                tags TEXT DEFAULT '',
                series TEXT DEFAULT '',
                image_url TEXT,
                author TEXT DEFAULT 'NATUREIVOY',
                featured INTEGER DEFAULT 0,
                status TEXT DEFAULT 'published',
                likes INTEGER DEFAULT 0,
                created_at TEXT NOT NULL
            )
            """
        )

        post_cols = {
            row["name"] for row in db.execute("PRAGMA table_info(posts)").fetchall()
        }
        if "status" not in post_cols:
            db.execute("ALTER TABLE posts ADD COLUMN status TEXT DEFAULT 'published'")
            db.execute("UPDATE posts SET status = 'published' WHERE status IS NULL")
        if "likes" not in post_cols:
            db.execute("ALTER TABLE posts ADD COLUMN likes INTEGER DEFAULT 0")
            db.execute("UPDATE posts SET likes = 0 WHERE likes IS NULL")
        if "tags" not in post_cols:
            db.execute("ALTER TABLE posts ADD COLUMN tags TEXT DEFAULT ''")
            db.execute("UPDATE posts SET tags = '' WHERE tags IS NULL")
        if "series" not in post_cols:
            db.execute("ALTER TABLE posts ADD COLUMN series TEXT DEFAULT ''")
            db.execute("UPDATE posts SET series = '' WHERE series IS NULL")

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

        db.execute(
            """
            CREATE TABLE IF NOT EXISTS comments (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                post_id INTEGER NOT NULL,
                author_name TEXT NOT NULL,
                author_email TEXT DEFAULT '',
                body TEXT NOT NULL,
                status TEXT DEFAULT 'pending',
                created_at TEXT NOT NULL,
                FOREIGN KEY (post_id) REFERENCES posts(id) ON DELETE CASCADE
            )
            """
        )

        db.execute(
            """
            CREATE TABLE IF NOT EXISTS subscribers (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                email TEXT UNIQUE NOT NULL,
                status TEXT DEFAULT 'active',
                created_at TEXT NOT NULL
            )
            """
        )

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
                    "AI, Future, Innovation",
                    DEFAULT_SERIES_NAME,
                    "https://images.unsplash.com/photo-1677442136019-21780ecad995",
                    1,
                    "published",
                    0,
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
                    "Learning, Growth, Habits",
                    DEFAULT_SERIES_NAME,
                    "https://images.unsplash.com/photo-1455390582262-044cdead277a",
                    0,
                    "published",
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
                    "Software, Engineering, Calm Tech",
                    DEFAULT_SERIES_NAME,
                    "https://images.unsplash.com/photo-1504711434969-e33886168f5c",
                    0,
                    "published",
                    0,
                ),
            ]

            for post in samples:
                db.execute(
                    """
                    INSERT INTO posts
                    (title, slug, excerpt, content, category, tags, series,
                     image_url, featured, status, likes, created_at)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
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
app.jinja_env.globals["parse_tags"] = parse_tags
app.jinja_env.globals["reading_time_minutes"] = reading_time_minutes
app.jinja_env.globals["render_markdown"] = render_markdown


@app.before_request
def protect_forms():
    if request.method == "POST":
        token = (
            request.form.get("_csrf_token")
            or request.headers.get("X-CSRF-Token")
        )
        expected = session.get("_csrf_token")

        if not token or not expected or not secrets.compare_digest(
            token, expected
        ):
            abort(400, description="Invalid form security token.")


@app.after_request
def apply_security_headers(response):
    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    response.headers.setdefault("X-Frame-Options", "SAMEORIGIN")
    response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
    response.headers.setdefault(
        "Permissions-Policy", "camera=(), microphone=(), geolocation=()"
    )
    return response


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
        "site_name": "NATUREIVOY BLOGS",
        "app_version": APP_VERSION,
        "default_series_name": DEFAULT_SERIES_NAME,
        "default_series_slug": DEFAULT_SERIES_SLUG,
        "author_bio_name": AUTHOR_BIO_NAME,
        "author_bio_text": AUTHOR_BIO_TEXT,
        "author_social_github": AUTHOR_SOCIAL_GITHUB,
        "author_social_x": AUTHOR_SOCIAL_X,
        "author_social_linkedin": AUTHOR_SOCIAL_LINKEDIN,
    }


@app.route("/healthz")
def healthz():
    with get_db() as db:
        db.execute("SELECT 1").fetchone()
    return jsonify({"status": "ok", "version": APP_VERSION})


@app.route("/")
def index():
    search = request.args.get("q", "").strip()
    category = request.args.get("category", "").strip()
    page = request.args.get("page", 1, type=int)

    query = "SELECT * FROM posts WHERE status = 'published'"
    params = []

    if search:
        query += " AND (title LIKE ? OR excerpt LIKE ? OR content LIKE ? OR tags LIKE ? OR series LIKE ?)"
        term = f"%{search}%"
        params.extend([term, term, term, term, term])

    if category:
        query += " AND LOWER(category) = LOWER(?)"
        params.append(category)

    query += " ORDER BY featured DESC, created_at DESC"

    with get_db() as db:
        all_posts = db.execute(query, params).fetchall()
        featured = db.execute(
            """
            SELECT * FROM posts
            WHERE status = 'published' AND featured = 1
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
        liked_post_ids=session.get("liked_posts", []),
    )


@app.route("/api/search")
def api_search():
    q = (request.args.get("q") or "").strip()[:100]
    if not q:
        return jsonify({"results": []})

    term = f"%{q}%"
    with get_db() as db:
        rows = db.execute(
            """
            SELECT title, slug, category, tags, excerpt
            FROM posts
            WHERE status = 'published'
              AND (title LIKE ? OR category LIKE ? OR tags LIKE ? OR excerpt LIKE ?)
            ORDER BY featured DESC, created_at DESC
            LIMIT 6
            """,
            (term, term, term, term),
        ).fetchall()

    results = [
        {
            "title": r["title"],
            "category": r["category"],
            "tags": r["tags"] or "",
            "url": url_for("post_detail", slug=r["slug"]),
        }
        for r in rows
    ]
    return jsonify({"results": results})


@app.route("/saved")
def saved_page():
    with get_db() as db:
        posts = db.execute(
            """
            SELECT * FROM posts
            WHERE status = 'published'
            ORDER BY featured DESC, created_at DESC
            """
        ).fetchall()

    return render_template(
        "saved.html",
        all_posts=posts,
        liked_post_ids=session.get("liked_posts", []),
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
                WHERE status = 'published' AND LOWER(category) = LOWER(?)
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
        liked_post_ids=session.get("liked_posts", []),
    )


@app.route("/tag/<tag_slug>")
def tag_page(tag_slug):
    clean_slug = slugify(tag_slug)
    if not clean_slug:
        abort(404)

    page = request.args.get("page", 1, type=int)

    with get_db() as db:
        published_posts = db.execute(
            """
            SELECT * FROM posts
            WHERE status = 'published' AND tags != ''
            ORDER BY featured DESC, created_at DESC
            """
        ).fetchall()

        tag_name = clean_slug.replace("-", " ").title()
        matched_posts = []

        for post in published_posts:
            for item in parse_tags(post["tags"]):
                if item["slug"] == clean_slug:
                    tag_name = item["name"]
                    matched_posts.append(post)
                    break

    posts, current_page, total_pages, total_posts = paginate_items(matched_posts, page)

    return render_template(
        "tag.html",
        tag_name=tag_name,
        tag_slug=clean_slug,
        posts=posts,
        page=current_page,
        total_pages=total_pages,
        total_posts=total_posts,
        liked_post_ids=session.get("liked_posts", []),
    )


@app.route("/series/<series_slug>")
def series_page(series_slug):
    clean_slug = slugify(series_slug)
    if not clean_slug:
        abort(404)

    page = request.args.get("page", 1, type=int)

    with get_db() as db:
        published_posts = db.execute(
            """
            SELECT * FROM posts
            WHERE status = 'published'
            ORDER BY featured DESC, created_at DESC
            """
        ).fetchall()

        series_name = (
            DEFAULT_SERIES_NAME
            if clean_slug == DEFAULT_SERIES_SLUG
            else clean_slug.replace("-", " ").title()
        )
        matched_posts = []

        for post in published_posts:
            raw_series = (post["series"] or "").strip()
            if raw_series and slugify(raw_series) == clean_slug:
                series_name = raw_series
                matched_posts.append(post)

        using_fallback = False
        if not matched_posts and clean_slug == DEFAULT_SERIES_SLUG:
            matched_posts = published_posts
            using_fallback = True

    posts, current_page, total_pages, total_posts = paginate_items(matched_posts, page)

    return render_template(
        "series.html",
        series_name=series_name,
        series_slug=clean_slug,
        posts=posts,
        using_fallback=using_fallback,
        page=current_page,
        total_pages=total_pages,
        total_posts=total_posts,
        liked_post_ids=session.get("liked_posts", []),
    )


@app.route("/og-card/<slug>.png")
def og_card_png(slug):
    if not HAS_PIL or Image is None or ImageDraw is None or ImageFont is None:
        abort(404)

    with get_db() as db:
        post = db.execute(
            "SELECT title, category, excerpt FROM posts WHERE slug = ? AND status = 'published'",
            (slug,),
        ).fetchone()

    if not post:
        abort(404)

    width, height = 1200, 630
    img = Image.new("RGB", (width, height), "#ece1db")
    draw = ImageDraw.Draw(img)

    draw.ellipse((-120, -120, 480, 480), fill="#d8ebe6")
    draw.ellipse((780, 260, 1340, 820), fill="#e4d6ce")
    draw.rounded_rectangle(
        (56, 56, width - 56, height - 56),
        radius=32,
        fill="#faf6f3",
        outline="#078673",
        width=3,
    )

    font_sm = ImageFont.load_default()
    font_lg = ImageFont.load_default()

    draw.text(
        (104, 118),
        f"NATUREIVOY BLOGS  •  {(post['category'] or 'ARTICLE').upper()}",
        fill="#078673",
        font=font_sm,
    )

    title_words = (post["title"] or "").split()
    lines = []
    current = ""
    for w in title_words:
        candidate = f"{current} {w}".strip()
        if len(candidate) <= 34:
            current = candidate
        else:
            lines.append(current)
            current = w
    if current:
        lines.append(current)

    y_pos = 185
    for line in lines[:4]:
        draw.text((104, y_pos), line, fill="#0c233c", font=font_lg)
        y_pos += 38

    excerpt_text = (post["excerpt"] or "")[:140]
    draw.text((104, min(y_pos + 24, 430)), excerpt_text, fill="#4b6178", font=font_sm)
    draw.text((104, 520), "natureivoy.com", fill="#0c233c", font=font_sm)

    buf = io.BytesIO()
    img.save(buf, format="PNG", optimize=True)
    buf.seek(0)
    return send_file(buf, mimetype="image/png")


@app.route("/post/<slug>")
def post_detail(slug):
    with get_db() as db:
        post = db.execute(
            "SELECT * FROM posts WHERE slug = ?", (slug,)
        ).fetchone()

        if not post:
            abort(404)

        if post["status"] != "published" and not session.get("admin"):
            abort(404)

        related = db.execute(
            """
            SELECT * FROM posts
            WHERE status = 'published' AND category = ? AND id != ?
            ORDER BY created_at DESC LIMIT 3
            """,
            (post["category"], post["id"]),
        ).fetchall()

        comments = db.execute(
            """
            SELECT * FROM comments
            WHERE post_id = ? AND status = 'approved'
            ORDER BY created_at ASC
            """,
            (post["id"],),
        ).fetchall()

    post_url = url_for("post_detail", slug=post["slug"], _external=True)
    raw_img = (post["image_url"] or "").strip()
    if raw_img.startswith("/"):
        og_image = url_for("index", _external=True).rstrip("/") + raw_img
    elif raw_img.startswith(("http://", "https://")):
        og_image = raw_img
    elif HAS_PIL:
        og_image = url_for("og_card_png", slug=post["slug"], _external=True)
    else:
        og_image = ""

    article_ld = {
        "@context": "https://schema.org",
        "@type": "Article",
        "headline": post["title"],
        "description": post["excerpt"],
        "author": {
            "@type": "Person",
            "name": post["author"] or AUTHOR_BIO_NAME,
        },
        "datePublished": post["created_at"],
        "mainEntityOfPage": {
            "@type": "WebPage",
            "@id": post_url,
        },
        "publisher": {
            "@type": "Organization",
            "name": "NATUREIVOY BLOGS",
        },
    }
    if og_image:
        article_ld["image"] = [og_image]

    article_json_ld = json.dumps(article_ld).replace("</", "<\\/")

    return render_template(
        "post.html",
        post=post,
        related=related,
        comments=comments,
        post_url=post_url,
        og_image=og_image,
        article_json_ld=article_json_ld,
        liked_post_ids=session.get("liked_posts", []),
    )


@app.route("/post/<slug>/comment", methods=["POST"])
def add_comment(slug):
    author_name = " ".join(request.form.get("author_name", "").strip().split())[:80]
    author_email = request.form.get("author_email", "").strip()[:120]
    body = request.form.get("body", "").strip()[:1500]
    honeypot = request.form.get("website", "").strip()

    if honeypot:
        return redirect(url_for("post_detail", slug=slug) + "#comments")

    with get_db() as db:
        post = db.execute(
            "SELECT id, status FROM posts WHERE slug = ?", (slug,)
        ).fetchone()

        if not post:
            abort(404)

        if post["status"] != "published" and not session.get("admin"):
            abort(404)

        if not author_name or not body:
            flash("Please enter your name and comment before submitting.", "error")
            return redirect(url_for("post_detail", slug=slug) + "#comments")

        if author_email and not is_valid_email(author_email):
            flash("Please provide a valid email address or leave it optional.", "error")
            return redirect(url_for("post_detail", slug=slug) + "#comments")

        initial_status = "approved" if session.get("admin") else "pending"

        db.execute(
            """
            INSERT INTO comments
            (post_id, author_name, author_email, body, status, created_at)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (
                post["id"],
                author_name,
                author_email,
                body,
                initial_status,
                datetime.now(timezone.utc).isoformat(),
            ),
        )

    if initial_status == "approved":
        flash("Comment published.", "success")
    else:
        flash("Thank you! Your comment is awaiting moderation.", "success")

    return redirect(url_for("post_detail", slug=slug) + "#comments")


@app.route("/subscribe", methods=["POST"])
def subscribe():
    email = request.form.get("email", "").strip().lower()[:160]
    next_url = request.referrer or url_for("index")

    if not is_valid_email(email):
        flash("Please enter a valid email address to subscribe.", "error")
        return redirect(next_url)

    unsub_url = url_for(
        "unsubscribe",
        token=make_unsubscribe_token(email),
        email=email,
        _external=True,
    )

    with get_db() as db:
        existing = db.execute(
            "SELECT id, status FROM subscribers WHERE LOWER(email) = LOWER(?)",
            (email,),
        ).fetchone()

        if existing:
            if existing["status"] != "active":
                db.execute(
                    "UPDATE subscribers SET status = 'active' WHERE id = ?",
                    (existing["id"],),
                )
                flash(
                    f"Welcome back! Subscription active. Unsubscribe anytime: {unsub_url}",
                    "success",
                )
            else:
                flash(
                    f"Already subscribed to NATUREIVOY BLOGS. Unsubscribe link: {unsub_url}",
                    "success",
                )
        else:
            db.execute(
                """
                INSERT INTO subscribers (email, status, created_at)
                VALUES (?, 'active', ?)
                """,
                (email, datetime.now(timezone.utc).isoformat()),
            )
            flash(
                f"Welcome to NATUREIVOY BLOGS! Unsubscribe anytime: {unsub_url}",
                "success",
            )

    return redirect(next_url)


@app.route("/unsubscribe/<token>")
def unsubscribe(token):
    email = (request.args.get("email") or "").strip().lower()
    if not is_valid_email(email) or not verify_unsubscribe_token(email, token):
        flash("Invalid or expired unsubscribe link.", "error")
        return redirect(url_for("index"))

    with get_db() as db:
        sub = db.execute(
            "SELECT id FROM subscribers WHERE LOWER(email) = LOWER(?)",
            (email,),
        ).fetchone()
        if sub:
            db.execute(
                "UPDATE subscribers SET status = 'unsubscribed' WHERE id = ?",
                (sub["id"],),
            )

    flash(f"{email} has been unsubscribed from NATUREIVOY BLOGS dispatches.", "success")
    return redirect(url_for("index"))


@app.route("/api/posts/<int:post_id>/like", methods=["POST"])
def toggle_post_like(post_id):
    payload = request.get_json(silent=True) or {}
    action = payload.get("action", "toggle")

    liked_ids = set(session.get("liked_posts", []))
    already_liked = post_id in liked_ids

    with get_db() as db:
        post = db.execute(
            "SELECT id, likes, status FROM posts WHERE id = ?", (post_id,)
        ).fetchone()

        if not post:
            abort(404)

        if post["status"] != "published" and not session.get("admin"):
            abort(404)

        current_likes = int(post["likes"] or 0)

        if action == "unlike" or (action == "toggle" and already_liked):
            next_likes = max(0, current_likes - 1)
            liked_ids.discard(post_id)
            now_liked = False
        else:
            next_likes = current_likes + 1
            liked_ids.add(post_id)
            now_liked = True

        db.execute(
            "UPDATE posts SET likes = ? WHERE id = ?", (next_likes, post_id)
        )

    session["liked_posts"] = sorted(liked_ids)
    return jsonify({"post_id": post_id, "likes": next_likes, "liked": now_liked})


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
        "saved_page",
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

    urls.append(
        {
            "loc": url_for("series_page", series_slug=DEFAULT_SERIES_SLUG, _external=True),
            "lastmod": None,
            "priority": "0.7",
        }
    )

    with get_db() as db:
        categories = get_all_categories(db)
        tags = get_all_tags(db)
        posts = db.execute(
            """
            SELECT slug, created_at FROM posts
            WHERE status = 'published'
            ORDER BY created_at DESC
            """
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

    for tag in tags:
        urls.append(
            {
                "loc": url_for("tag_page", tag_slug=tag["slug"], _external=True),
                "lastmod": None,
                "priority": "0.6",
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
            WHERE status = 'published'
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
            "    <title>NATUREIVOY BLOGS</title>",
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
        ip_addr = _client_ip()
        if _is_login_locked(ip_addr):
            flash("Too many failed login attempts. Please wait 5 minutes and try again.", "error")
            return render_template("login.html"), 429

        username = request.form.get("username", "")
        password = request.form.get("password", "")

        if secrets.compare_digest(username, ADMIN_USERNAME) and secrets.compare_digest(
            password, ADMIN_PASSWORD
        ):
            _clear_failed_logins(ip_addr)
            session.clear()
            session["admin"] = True
            flash("Welcome to your dashboard!", "success")
            return redirect(url_for("admin"))

        _record_failed_login(ip_addr)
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
        comments = db.execute(
            """
            SELECT c.*, p.title AS post_title, p.slug AS post_slug
            FROM comments c
            JOIN posts p ON p.id = c.post_id
            ORDER BY CASE WHEN c.status = 'pending' THEN 0 ELSE 1 END,
                     c.created_at DESC
            """
        ).fetchall()
        subscribers = db.execute(
            """
            SELECT * FROM subscribers ORDER BY created_at DESC
            """
        ).fetchall()

    published_count = sum(1 for p in posts if p["status"] == "published")
    draft_count = sum(1 for p in posts if p["status"] != "published")
    total_likes = sum(int(p["likes"] or 0) for p in posts)
    pending_comments = sum(1 for c in comments if c["status"] == "pending")

    return render_template(
        "admin.html",
        posts=posts,
        messages=messages,
        comments=comments,
        subscribers=subscribers,
        published_count=published_count,
        draft_count=draft_count,
        total_likes=total_likes,
        pending_comments=pending_comments,
    )


@app.route("/admin/backup", methods=["POST"])
@admin_required
def backup_database():
    fd, temp_path = tempfile.mkstemp(prefix="natureivoy_backup_", suffix=".db")
    os.close(fd)

    src_conn = sqlite3.connect(DATABASE)
    dst_conn = sqlite3.connect(temp_path)
    try:
        src_conn.backup(dst_conn)
    finally:
        dst_conn.close()
        src_conn.close()

    @after_this_request
    def cleanup_temp(response):
        try:
            os.remove(temp_path)
        except OSError:
            pass
        return response

    stamp = datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S")
    return send_file(
        temp_path,
        as_attachment=True,
        download_name=f"natureivoy-blog-{stamp}.db",
        mimetype="application/octet-stream",
    )


@app.route("/admin/comments/<int:comment_id>/toggle", methods=["POST"])
@admin_required
def toggle_comment_status(comment_id):
    with get_db() as db:
        row = db.execute(
            "SELECT status FROM comments WHERE id = ?", (comment_id,)
        ).fetchone()
        if not row:
            abort(404)
        next_status = "pending" if row["status"] == "approved" else "approved"
        db.execute(
            "UPDATE comments SET status = ? WHERE id = ?",
            (next_status, comment_id),
        )

    flash(
        "Comment approved and visible on article."
        if next_status == "approved"
        else "Comment hidden from public view.",
        "success",
    )
    return redirect(url_for("admin") + "#comments-admin")


@app.route("/admin/comments/<int:comment_id>/delete", methods=["POST"])
@admin_required
def delete_comment(comment_id):
    with get_db() as db:
        db.execute("DELETE FROM comments WHERE id = ?", (comment_id,))

    flash("Comment deleted.", "success")
    return redirect(url_for("admin") + "#comments-admin")


@app.route("/admin/subscribers/export.csv", methods=["POST"])
@admin_required
def export_subscribers_csv():
    with get_db() as db:
        rows = db.execute(
            "SELECT email, status, created_at FROM subscribers ORDER BY created_at DESC"
        ).fetchall()

    buffer = io.StringIO()
    writer = csv.writer(buffer)
    writer.writerow(["email", "status", "subscribed_at"])
    for row in rows:
        writer.writerow([row["email"], row["status"], row["created_at"]])

    stamp = datetime.now(timezone.utc).strftime("%Y%m%d")
    return Response(
        buffer.getvalue(),
        mimetype="text/csv",
        headers={
            "Content-Disposition": f"attachment; filename=natureivoy-subscribers-{stamp}.csv"
        },
    )


@app.route("/admin/subscribers/<int:subscriber_id>/delete", methods=["POST"])
@admin_required
def delete_subscriber(subscriber_id):
    with get_db() as db:
        db.execute("DELETE FROM subscribers WHERE id = ?", (subscriber_id,))

    flash("Subscriber removed.", "success")
    return redirect(url_for("admin") + "#subscribers-admin")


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


def _resolve_post_image(existing_url=""):
    uploaded_file = request.files.get("image_file")
    uploaded_url, upload_err = save_uploaded_image(uploaded_file)
    if upload_err:
        return None, upload_err

    if uploaded_url:
        return uploaded_url, None

    image_url = request.form.get("image_url", "").strip()
    if image_url:
        if not image_url.startswith(("https://", "http://", "/static/")):
            return None, "Image URL must start with http:// or https://."
        return image_url, None

    return "", None


@app.route("/admin/new", methods=["GET", "POST"])
@admin_required
def new_post():
    if request.method == "POST":
        title = request.form.get("title", "").strip()
        excerpt = request.form.get("excerpt", "").strip()
        content = request.form.get("content", "").strip()
        category = request.form.get("category", "").strip()
        tags = normalize_tags(request.form.get("tags", ""))
        series = " ".join(request.form.get("series", "").strip().split())
        status = "draft" if request.form.get("status") == "draft" else "published"
        featured = 1 if request.form.get("featured") == "on" else 0

        if not all([title, excerpt, content, category]):
            flash("Please fill in all required fields.", "error")
            return render_template("post_form.html", post=None)

        image_url, img_err = _resolve_post_image()
        if img_err:
            flash(img_err, "error")
            return render_template("post_form.html", post=None)

        with get_db() as db:
            db.execute(
                """
                INSERT INTO posts
                (title, slug, excerpt, content, category, tags, series,
                 image_url, featured, status, likes, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 0, ?)
                """,
                (
                    title,
                    make_slug(title),
                    excerpt,
                    content,
                    category,
                    tags,
                    series,
                    image_url,
                    featured,
                    status,
                    datetime.now(timezone.utc).isoformat(),
                ),
            )

        flash(
            "Draft saved!" if status == "draft" else "Article published successfully!",
            "success",
        )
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
        tags = normalize_tags(request.form.get("tags", ""))
        series = " ".join(request.form.get("series", "").strip().split())
        status = "draft" if request.form.get("status") == "draft" else "published"
        featured = 1 if request.form.get("featured") == "on" else 0

        if not all([title, excerpt, content, category]):
            flash("Please fill in all required fields.", "error")
            return render_template("post_form.html", post=post)

        image_url, img_err = _resolve_post_image(post["image_url"] or "")
        if img_err:
            flash(img_err, "error")
            return render_template("post_form.html", post=post)

        with get_db() as db:
            db.execute(
                """
                UPDATE posts
                SET title=?, excerpt=?, content=?, category=?, tags=?, series=?,
                    image_url=?, featured=?, status=?
                WHERE id=?
                """,
                (
                    title,
                    excerpt,
                    content,
                    category,
                    tags,
                    series,
                    image_url,
                    featured,
                    status,
                    post_id,
                ),
            )

        flash(
            "Draft updated!" if status == "draft" else "Article updated successfully!",
            "success",
        )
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


@app.errorhandler(413)
def file_too_large(error):
    flash("Uploaded image must be 5 MB or smaller.", "error")
    return redirect(request.referrer or url_for("admin"))


@app.errorhandler(500)
def internal_server_error(error):
    return render_template("500.html"), 500


init_db()

if __name__ == "__main__":
    debug_mode = os.getenv("FLASK_DEBUG", "").lower() in ("1", "true", "yes")
    port = int(os.getenv("PORT", "5000"))
    app.run(host="0.0.0.0", port=port, debug=debug_mode)