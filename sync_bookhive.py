#!/usr/bin/env python3
"""Bring BookHive reading status in line with a Goodreads library export.

Compares every buzz.bookhive.book record in your PDS with its row in the
Goodreads export and updates status and rating where they differ. Books in
the export that are not in BookHive are added from BookHive's catalog, found
by Goodreads ID or, failing that, by title and author (Goodreads gives every
edition its own ID). A book is not added when the library already has the
same catalog book or a record with the same title and author. The rest are
listed in the report to add by hand.

Field rules:
  status      read -> finished, currently-reading -> reading,
              to-read -> wantToRead, did-not-finish -> abandoned,
              any other shelf -> finished if it has a Date Read, else wantToRead
              (the same fallback BookHive's own importer uses)
  stars       Goodreads rating x 2 (BookHive stores 1-10). A rating of 0 in
              Goodreads never clears a BookHive rating.
  finishedAt  set only when a book becomes finished or has no finishedAt.
              Existing dates are left alone.

Uses the PDS client and matching from fix_bookhive_read_dates.py. The handle
comes from BSKY_HANDLE if set, otherwise from bsky_handle in config.local.json.
The app password comes from BSKY_APP_PASSWORD if set, otherwise from
bsky_app_password in config.local.json.

Usage:
    python sync_bookhive.py "goodreads_library_export (2).csv"            # dry run
    python sync_bookhive.py "goodreads_library_export (2).csv" --apply

Every run writes sync_bookhive_report.csv. An --apply run first saves the
records it will change to sync_bookhive_backup_<timestamp>.json, and updates
use swapRecord so a record changed elsewhere since it was read is left alone.
"""

from __future__ import annotations

import argparse
import csv
import json
import os
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

from config_loader import load_config
from fix_bookhive_read_dates import (
    COLLECTION, WRITE_DELAY, Export, Pds, _request, clean_isbn, export_date, same_book,
)

BOOKHIVE = "https://bookhive.buzz/xrpc"
CATALOG_DID = "did:plc:enu2j5xjlqsjaylv3du4myh4"  # @bookhive.buzz, owner of catalogBook records
DEFS = "buzz.bookhive.defs#"
SHELF_STATUS = {
    "read": "finished",
    "currently-reading": "reading",
    "to-read": "wantToRead",
    "did-not-finish": "abandoned",
}


def target_status(row: dict) -> str:
    shelf = row["Exclusive Shelf"].strip().lower()
    if shelf in SHELF_STATUS:
        return DEFS + SHELF_STATUS[shelf]
    return DEFS + ("finished" if export_date(row) else "wantToRead")


def target_stars(row: dict) -> int | None:
    r = float(row.get("My Rating") or 0)
    return int(round(r * 2)) if r > 0 else None


def noon_utc(date: str) -> str:
    return f"{date}T12:00:00.000Z"  # same calendar day across US zones


def desired_changes(value: dict, row: dict) -> dict:
    """Fields of `value` that should change to match `row`."""
    out = {}
    status = target_status(row)
    if value.get("status") != status:
        out["status"] = status
    stars = target_stars(row)
    if stars and value.get("stars") != stars:
        out["stars"] = stars
    date = export_date(row)
    if status == DEFS + "finished" and date and (
            "status" in out or not value.get("finishedAt")):
        out["finishedAt"] = noon_utc(date)
    return out


def catalog_lookup(row: dict) -> tuple[dict | None, str]:
    """Find the row's book in BookHive's catalog: (book, how it matched) or (None, "").

    First by Goodreads ID. Goodreads gives every edition its own ID and the
    catalog often holds a different edition, so failing that, the first search
    result with the same title and author."""
    gr = row["Book Id"].strip()
    try:
        ids = _request("GET", f"{BOOKHIVE}/buzz.bookhive.getBookIdentifiers",
                       params={"goodreadsId": gr})["bookIdentifiers"]
        book = _request("GET", f"{BOOKHIVE}/buzz.bookhive.getBook",
                        params={"id": ids["hiveId"]})["book"]
        return book, "goodreadsId"
    except RuntimeError:
        pass
    # The identifier index can lag the catalog, so search too. Title plus
    # author can miss a book that the title alone finds, so try both.
    title = row["Title"].split("(")[0].strip()
    for q in (f"{title} {row['Author']}", title):
        res = _request("GET", f"{BOOKHIVE}/buzz.bookhive.searchBooks",
                       params={"q": q, "limit": 25})
        books = res.get("books", [])
        by_id = [b for b in books if str((b.get("identifiers") or {}).get("goodreadsId")) == gr]
        if len(by_id) == 1:
            return by_id[0], "goodreadsId"
        by_title = [b for b in books if same_book(b.get("title"), b.get("authors"), row)]
        if by_title:
            return by_title[0], "title+author"
    return None, ""


def new_record(row: dict, book: dict) -> dict:
    hive_id = book["id"]
    rec = {
        "$type": COLLECTION,
        "title": book["title"],
        "authors": book["authors"],
        "hiveId": hive_id,
        "hiveBookUri": f"at://{CATALOG_DID}/buzz.bookhive.catalogBook/{hive_id}",
        "createdAt": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.000Z"),
        "status": target_status(row),
        "identifiers": {"hiveId": hive_id, "goodreadsId": row["Book Id"].strip()},
    }
    isbn13 = clean_isbn(row.get("ISBN13"))
    if isbn13:
        rec["identifiers"]["isbn13"] = isbn13
    stars, date = target_stars(row), export_date(row)
    if stars:
        rec["stars"] = stars
    if rec["status"] == DEFS + "finished" and date:
        rec["finishedAt"] = noon_utc(date)
    return rec


def from_config(key: str) -> str | None:
    """A value from config.json / config.local.json, ignoring placeholders."""
    v = load_config(Path(__file__).with_name("config.json")).get(key)
    return None if not v or v.startswith("YOUR_") else v


def run(args) -> int:
    handle = os.environ.get("BSKY_HANDLE") or from_config("bsky_handle")
    password = os.environ.get("BSKY_APP_PASSWORD") or from_config("bsky_app_password")
    if not handle or not password:
        print("Set the Bluesky handle (BSKY_HANDLE or bsky_handle) and app password "
              "(BSKY_APP_PASSWORD or bsky_app_password); the config keys go in "
              "config.local.json.", file=sys.stderr)
        return 2

    export = Export(Path(args.csv))
    pds = Pds(handle, password)
    records = pds.list_books()
    print(f"PDS {pds.did}: {len(records)} BookHive records; export: {len(export.rows)} rows")

    report, updates, creates = [], [], []
    matched_ids: set[int] = set()
    for rec in records:
        v = rec["value"]
        rows, method = export.match(v)
        matched_ids.update(id(r) for r in rows)
        line = {"title": v.get("title"), "rkey": rec["uri"].rsplit("/", 1)[-1],
                "shelf": "", "changes": "", "action": ""}
        if not rows:
            line["action"] = "skip: not in export"
        elif len({target_status(r) for r in rows}) > 1:
            line["action"] = "skip: ambiguous export match"
        else:
            row = rows[0]
            line["shelf"] = row["Exclusive Shelf"]
            ch = desired_changes(v, row)
            if not ch:
                continue  # already in sync; keep the report to things that need attention
            line["changes"] = "; ".join(f"{k}: {v.get(k)} -> {n}" for k, n in ch.items())
            line["action"] = "update"
            updates.append((rec, ch, line))
        report.append(line)

    for row in export.rows:
        if id(row) in matched_ids:
            continue
        line = {"title": row["Title"], "rkey": "", "shelf": row["Exclusive Shelf"],
                "changes": "", "action": ""}
        book, how = catalog_lookup(row)
        have = book and next((r["value"] for r in records
                              if r["value"].get("hiveId") == book["id"]
                              or same_book(r["value"].get("title"), r["value"].get("authors"), row)),
                             None)
        if not book:
            line["action"] = "skip: not found in BookHive's catalog (add in BookHive)"
        elif have:
            # Another edition is already in the library (often a Goodreads duplicate).
            line["action"] = "skip: already in BookHive"
            line["changes"] = f"as {have.get('title')}"
        else:
            rec = new_record(row, book)
            line["changes"] = f"new {rec['status'].split('#')[1]} {book['id']}"
            if how == "title+author":
                line["changes"] += f" (by title+author: {book['title']})"
            line["action"] = "add"
            creates.append((rec, line))
        report.append(line)

    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    if args.apply and updates:
        backup = Path(f"sync_bookhive_backup_{stamp}.json")
        backup.write_text(json.dumps([r for r, _, _ in updates], indent=2), encoding="utf-8")
        print(f"Backed up {len(updates)} records to {backup}")

    failed = 0
    for rec, ch, line in updates:
        if not args.apply:
            line["action"] = "would update"
            continue
        try:
            pds.put_book(line["rkey"], {**rec["value"], **ch}, rec["cid"])
            line["action"] = "updated"
        except RuntimeError as e:
            line["action"], failed = f"FAILED: {e}", failed + 1
        time.sleep(WRITE_DELAY)
    for rec, line in creates:
        if not args.apply:
            line["action"] = "would add"
            continue
        try:
            res = pds._call("POST", "com.atproto.repo.createRecord", body={
                "repo": pds.did, "collection": COLLECTION, "record": rec})
            line["action"], line["rkey"] = "added", res["uri"].rsplit("/", 1)[-1]
        except RuntimeError as e:
            line["action"], failed = f"FAILED: {e}", failed + 1
        time.sleep(WRITE_DELAY)

    out = Path("sync_bookhive_report.csv")
    with out.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["action", "title", "shelf", "changes", "rkey"])
        w.writeheader()
        w.writerows(sorted(report, key=lambda x: (x["action"], x["title"] or "")))
    for line in sorted(report, key=lambda x: (x["action"], x["title"] or "")):
        print(f"  {line['action']:<12} {line['title'][:60]:<60} {line['changes']}")
    print(f"Report: {out}")
    if not args.apply:
        print("Dry run only. Re-run with --apply to write.")
    return 1 if failed else 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("csv", help="Goodreads library export CSV")
    ap.add_argument("--apply", action="store_true", help="write changes (default is a dry run)")
    return run(ap.parse_args(argv))


if __name__ == "__main__":
    sys.exit(main())
