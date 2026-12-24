"""Create a traceable source-level register and potential duplicate review queue.

Usage from the AtlasGeo AI project root:
    python prepare_master.py --monbien data/raw/monbien_morocco_complete.csv --osm data/processed/agencies_enriched.csv --charika data/raw/charika_agencies.csv
No legal or licensing status is inferred. No external services are called.
"""
import argparse
import csv
import hashlib
import re
import unicodedata
from collections import Counter
from difflib import SequenceMatcher
from pathlib import Path

FIELDS = [
    "record_id", "company_name", "name_normalized", "source",
    "source_record_id", "source_url", "collection_date", "city_reported",
    "city_normalized", "admin_area", "latitude", "longitude",
    "location_basis", "address_reported", "declared_activity", "legal_form_reported",
    "record_type_hint", "legal_status", "license_status",
    "source_verification_status", "match_review_status", "candidate_pair_count",
]
REVIEW_FIELDS = [
    "record_id_a", "company_name_a", "source_a", "city_a", "admin_area_a", "source_url_a",
    "record_id_b", "company_name_b", "source_b", "city_b", "admin_area_b", "source_url_b",
    "name_similarity", "geography_evidence", "match_reason", "review_decision",
]

GENERIC = {
    "agence", "agences", "immobiliere", "immobilier", "immobilieres", "immobiliers",
    "immo", "real", "estate", "agency", "societe", "sarl", "sa", "sasu", "group",
    "groupe", "company", "properties", "property", "maroc", "morocco", "de", "du",
    "des", "la", "le", "les", "l", "d", "et", "a", "au", "and", "the",
}

CITY_ALIASES = {
    "tanger": "Tanger", "tanger medina": "Tanger", "tanger طنجة": "Tanger",
    "tangier": "Tanger", "kenitra": "Kénitra", "القنيطرة": "Kénitra",
    "fes": "Fès", "فاس": "Fès", "meknes": "Meknès", "temara": "Témara",
    "sale": "Salé", "tetouan": "Tétouan", "mohammedia": "Mohammedia",
    "had soualem": "Had Soualem", "soualem": "Had Soualem",
    "ben guerir": "Ben Guerir", "casablanca": "Casablanca", "rabat": "Rabat",
    "marrakech": "Marrakech", "oujda": "Oujda", "agadir": "Agadir",
    "el jadida": "El Jadida", "dar bouazza": "Dar Bouazza",
    "dakhla": "Dakhla", "bouskoura": "Bouskoura", "bouznika": "Bouznika",
    "essaouira": "Essaouira", "skhirat": "Skhirat", "benslimane": "Benslimane",
    "ifrane": "Ifrane", "nador": "Nador", "taroudant": "Taroudant",
    "martil": "Martil", "nouaceur": "Nouaceur", "safi": "Safi", "settat": "Settat",
    "taghazout": "Taghazout", "chefchaouen": "Chefchaouen",
    "guelmim": "Guelmim", "tan tan": "Tan-Tan",
}

def norm(value):
    value = unicodedata.normalize("NFKD", (value or "").casefold())
    value = "".join(c for c in value if not unicodedata.combining(c))
    return " ".join("".join(c if c.isalnum() else " " for c in value).split())


def core(value):
    return " ".join(t for t in norm(value).split() if t not in GENERIC)


def city_label(value):
    # Unknown/free-form city values stay in city_reported, not a fabricated city.
    return CITY_ALIASES.get(norm(value), "")


def read(path):
    with Path(path).open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def write(path, rows, fields):
    with Path(path).open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fields, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)


def type_hint(name, activity):
    n, a = norm(name), norm(activity)
    if not n:
        return "missing_name"
    if a:
        broker = re.search(r"agence|agent immobilier|transaction|intermediation|courtage", a)
        promotion = "promotion" in a
        if broker and promotion:
            return "brokerage_and_promotion_declared"
        if broker:
            return "brokerage_related_activity_declared"
        if promotion:
            return "promotion_activity_declared"
        return "other_declared_activity_review"
    if re.search(r"\bancfcc\b|تمويل القروض", n):
        return "possible_non_broker_name_signal"
    if re.search(r"\bpromotion\b|bureau de vente|lotissement|\bpromoteur\b|منعش عقارات", n):
        return "possible_developer_or_sales_office"
    if re.search(r"\b(agence|immo|immobiliere|immobilier|immobilieres|realty|real estate|property|properties|samssar)\b|عقار|سمسار", n):
        return "property_business_name_signal"
    return "unclassified_name_review"


def build_row(data, source):
    row = {k: "" for k in FIELDS}
    row["source"] = source
    row["company_name"] = data.get("name" if source == "OpenStreetMap" else "company_name", "").strip()
    row["name_normalized"] = norm(row["company_name"])
    row["city_reported"] = data.get("city", "").strip()
    row["city_normalized"] = city_label(row["city_reported"])
    row["collection_date"] = data.get("collection_date", "")
    row["legal_status"] = "not_verified"
    row["license_status"] = "not_verified"
    row["match_review_status"] = "no_candidate_found"
    row["candidate_pair_count"] = 0
    if source == "OpenStreetMap":
        oid = data["osm_id"]
        row["source_record_id"] = oid
        row["source_url"] = "https://www.openstreetmap.org/" + oid
        for col in ["latitude", "longitude", "admin_area"]:
            row[col] = data.get(col, "")
        row["location_basis"] = "OSM_object_coordinates_and_ADM2_boundary_match"
        row["source_verification_status"] = "OSM_mapped_object_not_legal_verification"
    elif source == "Charika.ma":
        row["source_url"] = data["charika_url"]
        row["source_record_id"] = row["source_url"].rsplit("-", 1)[-1]
        row["declared_activity"] = data.get("declared_activity", "")
        row["legal_form_reported"] = data.get("legal_form", "")
        row["location_basis"] = "directory_reported_city_and_address_not_geocoded"
        row["source_verification_status"] = "previous_Charika_seed_not_reverified"
    else:
        row["source_url"] = data["source_url"]
        row["source_record_id"] = row["source_url"].rsplit("/", 1)[-1]
        row["location_basis"] = "listing_directory_city_not_verified_office_location"
        row["source_verification_status"] = "advertiser_directory_profile"
    row["address_reported"] = data.get("address", "")
    row["record_type_hint"] = type_hint(row["company_name"], row["declared_activity"])
    key = f'{source}|{row["source_record_id"]}'
    row["record_id"] = "AG-" + hashlib.sha256(key.encode()).hexdigest()[:16]
    return row


def admin_city_overlap(city, admin):
    if not city or not admin:
        return False
    c = norm(city)
    a = norm(admin)
    if c == "tanger":
        c = "tangier"
    return bool(re.search(r"(?<!\w)" + re.escape(c) + r"(?!\w)", a))


def geography(a, b):
    ca, cb = a["city_normalized"], b["city_normalized"]
    if ca and cb and ca == cb:
        return "same_reported_city"
    if a["admin_area"] and b["admin_area"] and a["admin_area"] == b["admin_area"]:
        return "same_ADM2"
    if admin_city_overlap(ca, b["admin_area"]) or admin_city_overlap(cb, a["admin_area"]):
        return "directory_city_name_overlaps_ADM2"
    if ca and cb:
        return "different_reported_cities"
    return "location_not_comparable"


def similarity(a, b):
    return max(SequenceMatcher(None, a, b, autojunk=False).ratio(),
               SequenceMatcher(None, " ".join(sorted(a.split())), " ".join(sorted(b.split())), autojunk=False).ratio())


def candidate_pairs(rows):
    result = []
    keys = [(r["name_normalized"], core(r["company_name"])) for r in rows]
    for i, a in enumerate(rows):
        an, ac = keys[i]
        if len(ac.replace(" ", "")) < 4:
            continue
        for j in range(i + 1, len(rows)):
            b = rows[j]
            bn, bc = keys[j]
            if len(bc.replace(" ", "")) < 4:
                continue
            same_source = a["source"] == b["source"]
            # Within a source only exact, distinctive normalized names are considered.
            if same_source and an != bn:
                continue
            exact = an == bn
            same_core = ac == bc
            # Avoid excessive comparisons of unrelated cross-source names.
            if not (exact or same_core or (not same_source and ac[0] == bc[0])):
                continue
            geo = geography(a, b)
            nearby = geo in {"same_reported_city", "same_ADM2", "directory_city_name_overlaps_ADM2"}
            if exact and (not same_source or nearby):
                score, reason = 1.0, "exact_normalized_name"
            elif not same_source and nearby and same_core:
                score, reason = 1.0, "same_distinctive_name_after_generic_terms_removed"
            elif not same_source and nearby and min(len(ac), len(bc)) >= 5:
                score = similarity(ac, bc)
                if score < 0.90:
                    continue
                reason = "fuzzy_distinctive_name_similarity"
            else:
                continue
            item = {
                "name_similarity": round(score, 3), "geography_evidence": geo,
                "match_reason": reason, "review_decision": "",
            }
            for suffix, r in [("a", a), ("b", b)]:
                for field in ["record_id", "company_name", "source", "admin_area", "source_url"]:
                    item[f"{field}_{suffix}"] = r[field]
                item[f"city_{suffix}"] = r["city_normalized"]
            result.append(item)
            for r in (a,b):
                r["candidate_pair_count"] += 1
                r["match_review_status"] = "possible_duplicate_review_required"
    return sorted(result, key=lambda x: (-x["name_similarity"], x["source_a"], x["company_name_a"]))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--monbien", type=Path, default=Path("data/raw/monbien_morocco_complete.csv"))
    parser.add_argument("--osm", type=Path, default=Path("data/processed/agencies_enriched.csv"))
    parser.add_argument("--charika", type=Path, default=None)
    parser.add_argument("--charika-title-checked", nargs="*", default=[], help="Charika directory IDs whose profile titles have been manually rechecked; does not verify legal status")
    parser.add_argument("--output-dir", type=Path, default=Path("data/processed"))
    args = parser.parse_args()
    inputs = [(args.monbien, "mon-bien.ma"), (args.osm, "OpenStreetMap")]
    if args.charika:
        inputs.append((args.charika, "Charika.ma"))
    unique = {}
    duplicates = 0
    for path, source in inputs:
        for raw in read(path):
            row = build_row(raw, source)
            if source == "Charika.ma" and row["source_record_id"] in args.charika_title_checked:
                row["source_verification_status"] = "Charika_profile_title_rechecked_not_legal_verification"
            if row["record_id"] in unique:
                duplicates += 1
            else:
                unique[row["record_id"]] = row
    rows = list(unique.values())
    pairs = candidate_pairs(rows)
    args.output_dir.mkdir(parents=True, exist_ok=True)
    write(args.output_dir / "morocco_real_estate_master.csv", rows, FIELDS)
    write(args.output_dir / "entity_match_review.csv", pairs, REVIEW_FIELDS)
    print("Source records", len(rows), dict(Counter(r["source"] for r in rows)))
    print("Exact duplicate source IDs removed", duplicates)
    print("Candidate pairs", len(pairs))
    print("Records flagged", sum(r["candidate_pair_count"] > 0 for r in rows))
    print("Coordinates", sum(bool(r["latitude"] and r["longitude"]) for r in rows))
    print("Type hints", dict(Counter(r["record_type_hint"] for r in rows)))
    print("Cross-source pairs", sum(r["source_a"] != r["source_b"] for r in pairs))
    print("Output", args.output_dir)


if __name__ == "__main__":
    main()
