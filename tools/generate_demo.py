"""Generate entirely fictional data. The coordinates are simulated, not actual offices."""
import csv, random
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from merge_research import FIELDS, REVIEW_FIELDS
from geocoding import QUEUE_FIELDS
from prepare_master import norm

DEST=Path(__file__).resolve().parents[1]/"data"/"demo"
def write(name, fields, rows):
    with (DEST/name).open("w",encoding="utf-8",newline="") as f:
        w=csv.DictWriter(f,fields);w.writeheader();w.writerows(rows)
def generate():
    DEST.mkdir(parents=True,exist_ok=True)
    rng=random.Random(20261224)
    rows=[]; queue=[]; pairs=[]
    # City names orient the map only; offsets and companies are completely fabricated.
    centers=[("Casablanca",33.57,-7.61,36,.005),("Rabat",34.02,-6.84,23,.008),
             ("Tanger",35.77,-5.80,18,.012),("Marrakech",31.63,-8.00,15,.018),
             ("Agadir",30.43,-9.60,11,.023),("Errachidia",31.94,-4.43,6,.028),("Dakhla",23.72,-15.94,5,.030)]
    for city,lat,lon,n,spread in centers:
        for idx in range(n+8):
            i=len(rows)+1; rid=f"DEMO-{i:04}"
            name=f"Fictional agency {i:04}"
            r=dict.fromkeys(FIELDS,"")
            r.update(record_id=rid,company_name=name,name_normalized=norm(name),
                source=f"Synthetic source {'A' if i%2 else 'B'}",source_record_id=rid,source_url=f"https://example.invalid/demo/{rid}",
                collection_date="2026-12-24",city_reported=city,city_normalized=city,admin_area=city,
                latitude=round(lat+rng.gauss(0,spread),6) if idx<n else "",longitude=round(lon+rng.gauss(0,spread),6) if idx<n else "",
                location_basis="synthetic_demo_coordinate" if idx<n else "synthetic_demo_missing",
                address_reported=f"Fictional address {i:04}" if idx>=n else "",declared_activity="Fictional profile",
                legal_status="not_verified",license_status="not_verified",source_verification_status="synthetic_demo",
                match_review_status="no_candidate_found",candidate_pair_count="0",research_note="Simulation only; not a real company or office")
            if idx>=n:
                q={k:r.get(k,"") for k in QUEUE_FIELDS};q["geocode_review_status"]="pending"
                queue.append(q)
            rows.append(r)
    # Artificial duplicate suggestions for workflow demo.
    for a,b in [(rows[0],rows[1]),(rows[12],rows[13]),(rows[47],rows[48])]:
        p=dict.fromkeys(REVIEW_FIELDS,"")
        for s,r in [("a",a),("b",b)]:
            r.update(match_review_status="possible_duplicate_review_required",candidate_pair_count="1")
            for k,j in [("record_id","record_id"),("company_name","company_name"),("source","source"),("city","city_normalized"),("admin_area","admin_area"),("source_url","source_url")]:p[f"{k}_{s}"]=r[j]
        p.update(name_similarity="0.93",geography_evidence="same_reported_city",match_reason="synthetic test pair",review_decision="pending");pairs.append(p)
    write("morocco_real_estate_master.csv",FIELDS,rows)
    write("geocoding_queue.csv",QUEUE_FIELDS,queue)
    write("entity_match_review.csv",REVIEW_FIELDS,pairs)
if __name__=="__main__":generate()
