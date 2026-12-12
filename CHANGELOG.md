# Changelog

All notable changes to **NATUREIVOY BLOG** are documented in this file.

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