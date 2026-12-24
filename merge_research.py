"""Merge documented research observations into AtlasGeo. No synthetic geography or entity merge."""
import csv, hashlib, argparse
from collections import Counter
from pathlib import Path
from prepare_master import read, write, norm, FIELDS, REVIEW_FIELDS, candidate_pairs

BASE = Path(__file__).resolve().parent
FIELDS = FIELDS + ["secondary_source_url", "research_note"]

def merge(base, supplemental):
    rows = read(base)
    ids = {r["record_id"] for r in rows}
    for x in read(supplemental):
        r = dict.fromkeys(FIELDS, "")
        r.update(company_name=x["company_name"], name_normalized=norm(x["company_name"]),
                 source=x["source"], source_url=x["source_url"], collection_date=x["collection_date"],
                 city_reported=x["city"], city_normalized=x["city"],
                 address_reported=x["address"], declared_activity=x["activity"],
                 legal_form_reported=x["legal_form"], record_type_hint=x["type"],
                 source_verification_status=x["evidence"], legal_status="not_verified",
                 license_status="not_verified", latitude=x["latitude"], longitude=x["longitude"],
                 secondary_source_url=x["secondary_url"], research_note=x["note"],
                 location_basis="reported_professional_address_not_geocoded" if x["address"] else "city_name_only_unverified")
        if x["evidence"] == "unclaimed_directory_profile_city_conflict":
            r["city_normalized"] = ""
            r["location_basis"] = "conflicting_city_excluded_from_geography"
        if x["latitude"] and x["longitude"]:
            r["location_basis"] = "directory_published_GPS_not_field_verified"
        # Same source listing can contain separate branches. Address distinguishes observations.
        key = "|".join([x["source"], x["source_url"], norm(x["company_name"]), norm(x["address"])])
        r["source_record_id"] = "research-" + hashlib.sha256(key.encode()).hexdigest()[:16]
        r["record_id"] = "AG-" + hashlib.sha256(key.encode()).hexdigest()[:16]
        if r["record_id"] not in ids:
            rows.append(r)
            ids.add(r["record_id"])
    for r in rows:
        r["candidate_pair_count"] = 0
        r["match_review_status"] = "no_candidate_found"
    pairs = candidate_pairs(rows)
    return rows, pairs

def main():
    p = argparse.ArgumentParser()
    p.add_argument("--base", default=BASE/"data/master_v1.csv", type=Path)
    p.add_argument("--supplemental", default=BASE/"data/web_observations_2026-12-23.csv", type=Path)
    p.add_argument("--output-dir", default=BASE/"data", type=Path)
    a = p.parse_args()
    rows, pairs = merge(a.base, a.supplemental)
    a.output_dir.mkdir(parents=True, exist_ok=True)
    write(a.output_dir/"morocco_real_estate_master.csv", rows, FIELDS)
    write(a.output_dir/"entity_match_review.csv", pairs, REVIEW_FIELDS)
    print("Source observations:", len(rows))
    print("Sources:", dict(Counter(r["source"] for r in rows)))
    print("Reported cities:", len({r["city_normalized"] for r in rows if r["city_normalized"]}))
    print("Coordinates:", sum(bool(r["latitude"] and r["longitude"]) for r in rows))
    print("Review pairs:", len(pairs))
    print("Licenses verified:", sum(r["license_status"]!="not_verified" for r in rows))

if __name__ == "__main__":
    main()
