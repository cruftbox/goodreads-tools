# goodreads-tools

I'm a reader who likes to track what I've read. These are a couple of tools I built for myself to scratch that itch, sharing them here in case they're useful to someone else.

Three features:

- **Year in Books report** — a stable script that pulls your Goodreads read shelf and renders a one-page editorial-style summary (HTML / PDF / web PNG / social PNG) covering the **last 12 months on a rolling basis** — no need to wait for Goodreads' traditional year-end recap.
- **Sync to BookHive** — brings your [BookHive](https://bookhive.buzz) library on Bluesky in line with your Goodreads export: reading status, ratings and finished dates, plus books it doesn't have yet.
- **Goodreads → StoryGraph sync** (deprecated) — no longer maintained; see [docs/storygraph-sync.md](docs/storygraph-sync.md).

Only tested on Windows 11, but should work on macOS and Linux with Python installed.

> **Tip:** an LLM coding assistant (Claude Code, ChatGPT, Cursor, etc.) is genuinely helpful when installing or debugging this — especially the browser-based rendering, which can break in interesting ways on new machines. If something doesn't work, paste the error into your assistant of choice.

---

## Feature: Year in Books report

<p align="center">
  <img src="docs/year-in-books-preview.png" alt="Year in Books preview — the 9:16 social card showing masthead, stats, monthly chart, and full book list" width="360">
</p>

Reads the **read shelf** from your Goodreads library export (Goodreads no longer offers shelf RSS feeds), windows the books to the last 12 months from today, looks up genres via the Google Books API (with a Goodreads page-scrape fallback when Google Books comes up empty), then renders an editorial one-page report in several formats:

- `output/year_in_books.html` — the single source of truth, generated from a Jinja2 template
- `output/year_in_books.pdf` — Letter portrait, vector
- `output/year_in_books_web.png` — 1600px wide, full-page render for web embed
- `output/year_in_books_social.png` — 1080×1920 card (9:16), a dense poster format with masthead + stats + chart + the full book list. Sized for Instagram Stories and feed-based social platforms (Bluesky, Mastodon)

**Getting the export:** on Goodreads, go to *My Books → Import and export → Export Library*, then download the CSV. Put it in the project directory; any file named `goodreads_library_export*.csv` works, and the newest one by modification time is used. These files are gitignored.

Books on your Goodreads shelf with no read date set are skipped (they have no place in a date-windowed view). A warning lists their titles after rendering so you can set a date on Goodreads and re-export if you want them included.

Rendering uses Playwright (headless Chromium) to print the HTML to PDF and screenshot it at two breakpoints, so PDF and web output stay perfectly consistent with what you see in a browser.

**Run from the command line:**

```bash
python goodreads_stats.py
```

Optional flags: `--csv PATH` (use a specific export instead of the newest one in the project directory), `--start-date` / `--end-date YYYY-MM-DD` (custom range), `--theme classic|holiday|midyear` (report style; default `classic`), `--output-dir DIR` (default `output`), `--config PATH` (default `config.json`).

No credentials are needed. Set `first_name` in config to title the report "*Name*'s Year in Books"; without it the title is "Your Year in Books".

**Using the web UI:** pick a date range and a style (Classic, Holiday / year-end, or Mid-year library), then click *Generate*. Non-classic styles add their name to the output filenames.

<p align="center">
  <img src="docs/web-ui-preview.png" alt="The local web UI: a Goodreads import card for choosing the export file, a Sync to BookHive card with Preview and Apply, and a Generate Year in Books card with start and end dates and a style selector" width="500">
</p>

---

## Feature: Sync to BookHive

[BookHive](https://bookhive.buzz) is a book tracker built on Bluesky's AT Protocol (atproto). Your BookHive library isn't stored by BookHive: each book is a `buzz.bookhive.book` record in your own Bluesky account, and BookHive reads those records from there.

`sync_bookhive.py` brings those records in line with your Goodreads library export:

- **Updates** each book's status (from its Goodreads shelf), stars (Goodreads rating × 2; BookHive uses 1-10) and finished date (from Date Read).
- **Adds** books that are in the export but not in BookHive, when BookHive's catalog has them. It looks them up by Goodreads ID, then by title and author, since Goodreads gives every edition its own ID. It never adds a book your library already has.
- **Lists** everything it skipped in `sync_bookhive_report.csv`, such as books BookHive's catalog doesn't have, so you can add them by hand.

The Goodreads export has no start dates, so the sync doesn't set BookHive's started date.

**Run from the command line:**

```bash
python sync_bookhive.py goodreads_library_export.csv            # dry run: shows what would change
python sync_bookhive.py goodreads_library_export.csv --apply    # writes the changes
```

An `--apply` run first saves every record it will change to `sync_bookhive_backup_<timestamp>.json`. In the web UI, *Preview* is the dry run and *Apply* writes.

### How the sync gets access to your Bluesky account

The sync signs in to your account with an **app password**, a separate password you create in Bluesky under *Settings → Privacy and Security → App Passwords*. Never use your main password here.

Put your handle and the app password in `config.local.json` as `bsky_handle` and `bsky_app_password` (or set the `BSKY_HANDLE` and `BSKY_APP_PASSWORD` environment variables instead). On each run the sync:

1. Turns your handle into your account ID (DID) and finds the server that holds your data (your PDS).
2. Signs in to that server with the handle and app password, and gets back a short-lived access token.
3. Uses the token to read your `buzz.bookhive.book` records and to create or update them.

The token is thrown away when the run ends. BookHive never sees your password; it picks up the changed records from the network within seconds.

An app password can't change your account settings or delete your account, but it can read and write any record in your account, not only BookHive's. You can revoke it at any time on the same settings page.

---

## Feature: Goodreads → StoryGraph sync (deprecated)

> **Deprecated.** This feature is no longer maintained and is not in the web UI. `book_sync.py` remains in the repo but may break without notice as StoryGraph changes its site. Setup and usage are in [docs/storygraph-sync.md](docs/storygraph-sync.md).

---

## Prerequisites

- Python 3.8 or higher
- `pip` available on your `PATH`

## Install

```bash
git clone https://github.com/cruftbox/goodreads-tools.git
cd goodreads-tools
pip install -r requirements.txt
python -m playwright install chromium
```

The last step downloads a headless Chromium build (~150 MB) that the Year in Books report uses to render PDF/PNG output. It's a one-time setup and easy to miss — if the report fails with a Playwright error, this is probably why.

## Configure

Real credentials go in `config.local.json`, not `config.json`. `config.json` is tracked in git and should keep its placeholder values; `config.local.json` is gitignored and overrides `config.json` key-by-key when present, so your real values never end up in git history.

Create `config.local.json` next to `config.json`:

```json
{
    "first_name": "YOUR_FIRST_NAME",
    "bsky_handle": "you.bsky.social",
    "bsky_app_password": "xxxx-xxxx-xxxx-xxxx"
}
```

- **`first_name`**: optional, used in the Year in Books title.
- **`bsky_handle`** / **`bsky_app_password`**: your Bluesky handle and an app password, only needed for the BookHive sync. See [How the sync gets access to your Bluesky account](#how-the-sync-gets-access-to-your-bluesky-account).

## Run

The easiest way is the local web UI:

```bash
python app.py
```

This opens `http://127.0.0.1:5000` with one button per feature. The server binds to `127.0.0.1` only — it isn't reachable from other machines on your network.

You can also run the features directly from the command line — see the per-feature sections above.

## Troubleshooting

- **Year in Books fails with a Playwright / browser error.** You probably skipped `python -m playwright install chromium` during install. Run it.
- **BookHive sync can't sign in.** Check `bsky_handle` and `bsky_app_password` in `config.local.json`, and that the app password hasn't been revoked in Bluesky's settings.
- **Anything else.** Paste the error into an LLM coding assistant. Most install/runtime issues are environment-specific and fall well within what these assistants can debug.

## Safety note

`config.local.json` stores your passwords in plain text, including your Bluesky app password. It's already gitignored, so it won't be committed — keep it private regardless (e.g. don't attach it when sharing your project folder). The included `.gitignore` also excludes generated output.
