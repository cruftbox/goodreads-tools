# Goodreads → StoryGraph sync (deprecated)

> **Deprecated.** This feature is no longer maintained and is not in the web UI. `book_sync.py` remains in the repo and can still be run from the command line, but it may break without notice as StoryGraph changes its site.

> This one is a complete hack. StoryGraph doesn't expose a public API, so the only way to push books into it programmatically is to drive a real browser session and click through the UI. The script uses Selenium to do exactly that. It works on my machine; your mileage may vary.

It reads the same Goodreads library export as Year in Books (the newest `goodreads_library_export*.csv` in the project directory; Goodreads no longer offers RSS feeds) and mirrors books on your read shelf whose read date is within the last 30 days into your StoryGraph reading journal, with the correct completion date. Export from Goodreads before syncing so recent books are in the file. Books with no read date set are skipped. The 30-day window is `SYNC_WINDOW_DAYS` at the top of `book_sync.py`.

## Requirements

- Google Chrome installed
- StoryGraph credentials in `config.local.json`:

```json
{
    "storygraph_email": "YOUR_STORYGRAPH_EMAIL",
    "storygraph_password": "YOUR_STORYGRAPH_PASSWORD"
}
```

## Run

```bash
python book_sync.py
```

Chrome will open and you can watch it work. A `sync_log.txt` file in the project directory captures everything for later inspection.

## Troubleshooting

- **Fails to log in.** Re-check `storygraph_email` / `storygraph_password` in `config.local.json`. Check `sync_log.txt` for the actual error. The script also drops screenshots (e.g. `login_error.png`, `book_error_*.png`) into the project directory when something goes wrong; those are usually the fastest path to diagnosis.
- **Sees zero books to add.** Make sure the newest export in the project directory was downloaded after you finished the books, and that each one has a read date within the last 30 days on Goodreads.
