# Changelog

All notable changes to **NATUREIVOY BLOG** are documented in this file.

## [2.0.0] - 2026-12-16

### Added
- Production WSGI support (`gunicorn` and `waitress` in `requirements.txt` and `Procfile`) with `ProxyFix` middleware for HTTPS reverse-proxy deployments.
- Security response headers (`X-Content-Type-Options`, `X-Frame-Options`, `Referrer-Policy`, `Permissions-Policy`), login brute-force cooldown throttling, `/healthz` health check endpoint, SQLite WAL mode, and configurable `DATA_DIR` storage path.
- `.env.example` configuration template and environment-controlled `FLASK_DEBUG` startup flag.

## [1.8.0] - 2026-12-16

### Added
- Moderated reader comments (`comments` table with `ON DELETE CASCADE`, reader comment form on `templates/post.html` with spam honeypot, and Approve/Hide/Delete moderation queue in `templates/admin.html`).
- Dispatch newsletter subscriptions (`subscribers` table, footer signup form in `templates/base.html`, duplicate email handling, and CSV export/removal in `/admin`).
- Dashboard metrics for Total Likes, Pending Comments, and Subscribers alongside one-click SQLite database backup (`POST /admin/backup`).

## [1.7.0] - 2026-12-16

### Added
- Multi-tag system (`tags` column on `posts`, comma-separated tag input in `templates/post_form.html`, tag pills on cards and `templates/post.html`, dedicated `/tag/<tag_slug>` archive pages via `templates/tag.html`, and tag URLs in `/sitemap.xml`).
- Curated reading series (`series` column on `posts`, optional series field in `templates/post_form.html`, dedicated `/series/<series_slug>` collection pages via `templates/series.html`, and homepage/footer links to `Weekend Reading Stack`).
- OpenGraph (`og:*`), Twitter Card, and JSON-LD `Article` structured metadata on `templates/post.html` alongside OpenGraph defaults in `templates/base.html`.

## [1.6.0] - 2026-12-16

### Added
- Reading progress bar pinned below the sticky header on article pages (`templates/post.html`, `static/js/main.js`, `static/css/style.css`).
- Auto-generated Table of Contents (`ON THIS PAGE`) for articles with multiple subheadings (`h3`, `h4`).
- One-click **Copy Link** and **Share** controls on article pages with client-side toast notifications.
- Persistent SQLite article likes (`likes` column on `posts` and `POST /api/posts/<int:post_id>/like`) with CSRF token support (`<meta name="csrf-token">` in `templates/base.html` and `X-CSRF-Token` header) across article pages, homepage cards, and category archives.

## [1.5.0] - 2026-12-16

### Added
- Draft and published post status (`status` column) with admin draft preview support in `app.py`, `templates/post_form.html`, `templates/post.html`, and `templates/admin.html`.
- Safe Markdown rendering helper (`render_markdown`) supporting headings, bold, italic, inline code, blockquotes, and ordered/unordered lists.
- Local image upload support (`static/uploads/`) alongside external image URLs.

## [1.4.0] - 2026-12-13

### Added
- XML sitemap (`/sitemap.xml`), `robots.txt` (`/robots.txt`), and RSS 2.0 feed (`/feed.xml`) routes in `app.py` and autodiscovery link in `templates/base.html`.
- Pagination (`?page=`) on the homepage (`templates/index.html`) and category pages (`templates/category.html`) with editorial pagination controls in `static/css/style.css`.

## [1.3.0] - 2026-12-13

### Added
- Estimated reading time helper and display on article pages (`templates/post.html`).
- Dynamic meta descriptions on category pages (`templates/category.html`).
- Read/unread status toggle (`is_read`) for contact messages in `app.py` and `templates/admin.html`.
- HTTPS-aware `SESSION_COOKIE_SECURE` setting when running under `https://`.

## [1.2.0] - 2026-12-13

### Added
- High-craft UI transitions in `templates/base.html`, `templates/index.html`, `static/css/style.css`, and `static/js/main.js` (3D tilt, number pop-in, text state swaps, confetti burst, gooey plus reveal, icon swap, success check, avatar group hover, card stack hover, error state shake, input clear with dissolve, skeleton loader and reveal, text reveal, shimmer text, organic shimmer, dropdown menu morph, toast open/close, like button, learn more hover, and checkbox check).

## [1.1.0] - 2026-12-12

### Added
- Dedicated category routes (`/category/<category_slug>`) and `templates/category.html`.
- Dedicated pages for About, Contact, Privacy Policy, Cookie Policy, Terms & Conditions, Disclaimer, Copyright Policy, and Content Removal Policy.
- SQLite `messages` table with contact form submission on `/contact` and inbox management inside `/admin`.
- Cookie consent banner in `templates/base.html`, `static/css/style.css`, and `static/js/main.js`.
- `APP_VERSION` constant and `CHANGELOG.md` release tracking.

## [1.0.0] - 2026-12-12

### Added
- Core Flask application (`app.py`) with SQLite `posts` table, slug generation, search, category filtering, and CSRF protection.
- Editorial templates (`base.html`, `index.html`, `post.html`, `login.html`, `admin.html`, `post_form.html`, `404.html`), `static/css/style.css`, and `static/js/main.js`.
- Protected admin dashboard for creating, editing, featuring, and deleting articles.