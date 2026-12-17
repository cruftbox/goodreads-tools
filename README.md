# goodreads-tools

I'm a reader who likes to track what I've read. These are a couple of tools I built for myself to scratch that itch, sharing them here in case they're useful to someone else.

Two features:

- **Year in Books report** — a stable script that pulls your Goodreads read shelf and renders a one-page editorial-style summary (HTML / PDF / web PNG / social PNG) covering the **last 12 months on a rolling basis** — no need to wait for Goodreads' traditional year-end recap.
- **Goodreads → StoryGraph sync** (deprecated) — a complete hack to mirror recently read books from Goodreads into StoryGraph by driving a real browser session with Selenium. It is no longer maintained and has been removed from the web UI; the script is still in the repo.

Only tested on Windows 11, but should work on macOS and Linux with Python and Chrome installed.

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
  <img src="docs/web-ui-preview.png" alt="The local web UI after generating a Year in Books report — shows the Generate Year in Books button and the resulting HTML / PDF / Web PNG / Social Card PNG download links" width="500">
</p>

---

## Feature: Goodreads → StoryGraph sync (deprecated)

> **Deprecated.** This feature is no longer maintained and is not in the web UI. `book_sync.py` remains in the repo and can still be run from the command line, but it may break without notice as StoryGraph changes its site.

> This one is a complete hack. StoryGraph doesn't expose a public API, so the only way to push books into it programmatically is to drive a real browser session and click through the UI. The script uses Selenium to do exactly that. It works on my machine; your mileage may vary.

It reads the same Goodreads library export as Year in Books (the newest `goodreads_library_export*.csv` in the project directory; Goodreads no longer offers RSS feeds) and mirrors books on your read shelf whose read date is within the last 30 days into your StoryGraph reading journal, with the correct completion date. Export from Goodreads before syncing so recent books are in the file. Books with no read date set are skipped. The 30-day window is `SYNC_WINDOW_DAYS` at the top of `book_sync.py`.

**Run from the command line:**

```bash
python book_sync.py
```

Chrome will open and you can watch it work. A `sync_log.txt` file in the project directory captures everything for later inspection.

---

## Prerequisites

- Python 3.8 or higher
- Google Chrome installed (only for the deprecated StoryGraph sync)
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
    "storygraph_email": "YOUR_STORYGRAPH_EMAIL",
    "storygraph_password": "YOUR_STORYGRAPH_PASSWORD"
}
```

- **`first_name`**: optional, used in the Year in Books title.
- **`storygraph_email`** / **`storygraph_password`** — only needed for the deprecated StoryGraph sync. Otherwise leave these out.

## Run

The easiest way is the local web UI:

```bash
python app.py
```

This opens `http://127.0.0.1:5000` with one button per feature. The server binds to `127.0.0.1` only — it isn't reachable from other machines on your network.

You can also run the features directly from the command line — see the per-feature sections above.

## Troubleshooting

- **Year in Books fails with a Playwright / browser error.** You probably skipped `python -m playwright install chromium` during install. Run it.
- **StoryGraph sync (deprecated) fails to log in.** Re-check `storygraph_email` / `storygraph_password` in `config.local.json`. Check `sync_log.txt` for the actual error. The sync script also drops screenshots (e.g. `login_error.png`, `book_error_*.png`) into the project directory when something goes wrong — those are usually the fastest path to diagnosis.
- **StoryGraph sync (deprecated) sees zero books to add.** Make sure the newest export in the project directory was downloaded after you finished the books, and that each one has a read date within the last 30 days on Goodreads.
- **Anything else.** Paste the error into an LLM coding assistant. Most install/runtime issues are environment-specific and fall well within what these assistants can debug.

## Safety note

`config.local.json` stores your passwords in plain text. It's already gitignored, so it won't be committed — keep it private regardless (e.g. don't attach it when sharing your project folder). The included `.gitignore` also excludes generated output.
