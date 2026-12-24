"""Evidence-first geocoding queue. No external requests or approximate city points.

Fill coordinates, evidence, method, review note and reviewed date in the CSV.
Only approved_source_match records enter the model. The original master is immutable.
"""
import argparse
import os
import csv
from collections import Counter
from datetime import date
from math import isfinite
from pathlib import Path
from urllib.parse import urlparse

BASE = Path(__file__).resolve().parent
DEMO_DATA = BASE / "data" / "demo"
DATA = Path(os.environ.get("ATLASGEO_DATA_DIR", str(DEMO_DATA))).resolve()
DEMO_MODE = DATA == DEMO_DATA.resolve()
QUEUE_FIELDS = ["record_id", "company_name", "city_normalized", "address_reported",
                "source", "source_url", "secondary_source_url", "location_basis",
                "research_note", "latitude", "longitude", "geocode_evidence_url",
                "geocode_method", "geocode_review_status", "geocode_review_note",
                "geocode_review_date"]
STATUSES = {"pending", "candidate", "approved_source_match", "rejected"}
METHODS = {"published_office_coordinates", "osm_office_match", "authorized_address_geocoder", "field_verified_office"}


def read(path):
    with Path(path).open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def write(path, rows):
    path = Path(path)
    tmp = path.with_suffix(".tmp")
    with tmp.open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=QUEUE_FIELDS, extrasaction="ignore")
        w.writeheader()
        w.writerows(rows)
    tmp.replace(path)


def coord_pair(lat, lon):
    try:
        lat, lon = float(lat), float(lon)
    except (ValueError, TypeError):
        raise ValueError("invalid coordinate pair") from None
    if not (isfinite(lat) and isfinite(lon) and -90 <= lat <= 90 and -180 <= lon <= 180):
        raise ValueError("invalid coordinate pair")
    # Broad study-extent bounds are a sanity check, not a political boundary.
    if not (20 <= lat <= 36.5 and -18.5 <= lon <= -0.5):
        raise ValueError("coordinate outside study bounding box")
    return lat, lon


def safe_url(url):
    parsed = urlparse(url or "")
    return parsed.scheme in ("http", "https") and bool(parsed.hostname)


def apply_queue(master, queue):
    records = [dict(r) for r in master]
    by_id = {r["record_id"]: r for r in records}
    if len(by_id) != len(records):
        raise ValueError("Duplicate master record ID")
    seen = set()
    for r in records:
        for field in QUEUE_FIELDS[-5:]:
            r.setdefault(field, "")
    for q in queue:
        rid = q.get("record_id")
        try:
            if rid in seen or rid not in by_id:
                raise ValueError("duplicate or unknown record ID")
            seen.add(rid)
            r = by_id[rid]
            if any(q.get(k) != r.get(k) for k in ("company_name", "city_normalized", "address_reported", "source", "source_url")):
                raise ValueError("queue identity/address differs from master")
            status = q.get("geocode_review_status")
            if status not in STATUSES:
                raise ValueError("invalid review status")
            r["geocode_review_status"] = status
            if status != "approved_source_match":
                continue
            if r.get("latitude") or r.get("longitude") or not r.get("address_reported") or not r.get("city_normalized"):
                raise ValueError("already located, missing address/city or geographic conflict")
            coord_pair(q.get("latitude"), q.get("longitude"))
            if not safe_url(q.get("geocode_evidence_url")):
                raise ValueError("missing or invalid coordinate evidence URL")
            if q.get("geocode_method") not in METHODS:
                raise ValueError("method must document office-level precision")
            if not (q.get("geocode_review_note") or "").strip():
                raise ValueError("missing review note")
            date.fromisoformat(q.get("geocode_review_date") or "")
            for field in ("latitude", "longitude", *QUEUE_FIELDS[-5:]):
                r[field] = q[field]
            r["location_basis"] = "reviewed_office_source_match_not_field_verified" if q["geocode_method"] != "field_verified_office" else "field_verified_office"
        except (ValueError, TypeError, KeyError) as exc:
            raise ValueError(f"{rid}: {exc}") from exc
    return records


def queue_stats(queue):
    statuses = Counter(q["geocode_review_status"] for q in queue)
    return {"total": len(queue), "approved": statuses["approved_source_match"],
            "pending": statuses["pending"], "candidate": statuses["candidate"],
            "rejected": statuses["rejected"]}


def import_candidates(queue, candidates):
    """Import results from an authorized provider's offline CSV, for human review only."""
    by_id = {q["record_id"]: dict(q) for q in queue}
    seen = set()
    for c in candidates:
        rid = c.get("record_id")
        if rid not in by_id or rid in seen:
            raise ValueError(f"{rid}: unknown or repeated candidate")
        seen.add(rid)
        q = by_id[rid]
        if q["geocode_review_status"] in ("approved_source_match", "rejected"):
            raise ValueError(f"{rid}: existing review decision will not be overwritten")
        if c.get("address_reported") != q["address_reported"] or c.get("city_normalized") != q["city_normalized"]:
            raise ValueError(f"{rid}: candidate address or city mismatch")
        coord_pair(c.get("latitude"), c.get("longitude"))
        if not safe_url(c.get("geocode_evidence_url")) or c.get("geocode_method") not in METHODS:
            raise ValueError(f"{rid}: office-level evidence and method required")
        for k in ("latitude","longitude","geocode_evidence_url","geocode_method"):
            q[k] = c[k]
        q.update(geocode_review_status="candidate", geocode_review_note=c.get("geocode_review_note", ""),
                 geocode_review_date="")
    return list(by_id.values())


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--master", type=Path, default=DATA/"morocco_real_estate_master.csv")
    p.add_argument("--queue", type=Path, default=DATA/"geocoding_queue.csv")
    p.add_argument("--refresh", action="store_true", help="Append newly eligible addresses, preserving existing review decisions")
    p.add_argument("--import-candidates", type=Path, help="Import authorized offline geocoder results without approving them")
    args = p.parse_args()
    master, queue = read(args.master), read(args.queue)
    if args.refresh:
        ids = {q["record_id"] for q in queue}
        for r in master:
            if r["record_id"] not in ids and r["address_reported"] and r["city_normalized"] and not r["latitude"] and not r["longitude"] and "conflict" not in r["location_basis"]:
                queue.append({**{k: r.get(k, "") for k in QUEUE_FIELDS}, "geocode_review_status": "pending"})
        apply_queue(master, queue)
        write(args.queue, queue)
    if args.import_candidates:
        queue = import_candidates(queue, read(args.import_candidates))
        apply_queue(master, queue)
        write(args.queue, queue)
    records = apply_queue(master, queue)
    print("Queue:", queue_stats(queue))
    print("Geolocated observations:", sum(bool(r["latitude"] and r["longitude"]) for r in records), "/", len(records))


if __name__ == "__main__":
    main()
