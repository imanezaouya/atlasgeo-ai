"""AtlasGeo AI local API. All records are source observations, not verified agencies."""
import csv, io, json, sqlite3, pathlib, hashlib, re
from collections import Counter
from urllib.parse import urlparse, parse_qs
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from model import fit, configurations, pareto_flags, available_algorithms, ALGORITHMS
from geocoding import apply_queue, queue_stats, coord_pair, DATA, DEMO_MODE
from functools import lru_cache

BASE=pathlib.Path(__file__).resolve().parent
WEB=BASE/"web"
def read_csv(name):
    with (DATA/name).open(encoding="utf-8-sig",newline="") as f: return list(csv.DictReader(f))
QUEUE=read_csv("geocoding_queue.csv")
RECORDS=apply_queue(read_csv("morocco_real_estate_master.csv"), QUEUE)
PAIRS=read_csv("entity_match_review.csv")
for p in PAIRS:
    p["pair_id"]=hashlib.sha256((p["record_id_a"]+"|"+p["record_id_b"]).encode()).hexdigest()[:16]
BY_ID={p["pair_id"]:p for p in PAIRS}
POINTS=[r for r in RECORDS if r["latitude"] and r["longitude"] and "conflict" not in r["location_basis"]]
# Exact co-locations count once in training; all source observations remain visible.
POINT_COORDS=[coord_pair(r["latitude"],r["longitude"]) for r in POINTS]
LOCATIONS=tuple(dict.fromkeys(POINT_COORDS))
LOCATION_INDEX={p:i for i,p in enumerate(LOCATIONS)}
def db():
    conn=sqlite3.connect(DATA/"review_state.sqlite3",timeout=10)
    conn.execute("CREATE TABLE IF NOT EXISTS reviews (pair_id TEXT PRIMARY KEY, decision TEXT NOT NULL, updated_at TEXT DEFAULT CURRENT_TIMESTAMP)")
    return conn
def decisions():
    with db() as conn: return dict(conn.execute("SELECT pair_id, decision FROM reviews"))
def qval(q,key,default=""): return q.get(key,[default])[0]
def filtered(q):
    term=qval(q,"q").casefold().strip()
    source=qval(q,"source")
    city=qval(q,"city")
    review=qval(q,"review")
    return [r for r in RECORDS if (not source or r["source"]==source)
            and (not city or r["city_normalized"]==city)
            and (not review or r["match_review_status"]==review)
            and (not term or term in " ".join([r["company_name"],r["city_normalized"],r["city_reported"],r["admin_area"],r["name_normalized"],r["address_reported"],r["declared_activity"]]).casefold())]
def overview():
    cities=Counter(r["city_normalized"] for r in RECORDS if r["city_normalized"])
    return {"dataset_mode":"synthetic_demo" if DEMO_MODE else "local_authorized_dataset","records":len(RECORDS),"geolocated":len(POINTS),"city_count":len(cities),
            "sources":dict(Counter(r["source"] for r in RECORDS)), "city_counts":cities.most_common(),
            "addresses":sum(bool(r["address_reported"]) for r in RECORDS),
            "candidates":len(PAIRS),"reviewed":len(decisions()),"verified_licenses":sum(r["license_status"]!="not_verified" for r in RECORDS),
            "cities":sorted({r["city_normalized"] for r in RECORDS if r["city_normalized"]}),
            "source_coverage":dict(Counter(r["source"] for r in POINTS)),
            "gps_coverage_pct":round(len(POINTS)/len(RECORDS)*100,2) if RECORDS else None,
            "unique_locations":len(LOCATIONS), "geocoding":queue_stats(QUEUE),
            "gps_by_city":dict(Counter(r["city_normalized"] or r["admin_area"] or "Unknown" for r in POINTS))}
@lru_cache(maxsize=128)
def cached_fit(algorithm,eps,minimum,xi,cluster_size):
    return fit(LOCATIONS,algorithm,eps,minimum,xi,cluster_size)

def cluster_result(eps=1,minimum=4,algorithm="dbscan",xi=.05,cluster_size=5,include_points=True):
    labels,metrics=cached_fit(algorithm,eps,minimum,xi,cluster_size)
    result={**metrics,"geolocated_observations":len(POINTS),"dataset_records":len(RECORDS),
            "gps_coverage_pct":round(len(POINTS)/len(RECORDS)*100,2) if RECORDS else None}
    if include_points:
        result["points"]=[{"record_id":r["record_id"],"name":r["company_name"],
                           "admin_area":r["admin_area"] or r["city_normalized"],
                           "source":r["source"],"lat":p[0],"lon":p[1],"cluster":labels[LOCATION_INDEX[p]],
                           "url":r["source_url"],"geocode_evidence_url":r["geocode_evidence_url"],
                           "location_basis":r["location_basis"]}
                          for r,p in zip(POINTS,POINT_COORDS)]
    return result

def evaluate(algorithm="all"):
    algs=[a for a in ALGORITHMS if available_algorithms()[a]] if algorithm=="all" else [algorithm]
    rows=[]
    for a in algs:
        for config in configurations(a):
            result=cluster_result(config.get("eps",1),config["min_samples"],a,config.get("xi",.05),config.get("min_cluster_size",5),False)
            rows.append(result)
    return pareto_flags(rows)

class Handler(BaseHTTPRequestHandler):
    def json(self,obj,status=200):
        body=json.dumps(obj,ensure_ascii=False).encode()
        self.send_response(status); self.send_header("Content-Type","application/json; charset=utf-8")
        self.send_header("Content-Length",str(len(body))); self.end_headers(); self.wfile.write(body)
    def do_GET(self):
        u=urlparse(self.path); q=parse_qs(u.query); path=u.path
        try:
            if path=="/api/overview": return self.json(overview())
            if path=="/api/models": return self.json(available_algorithms())
            if path=="/api/geocoding": return self.json({"stats":queue_stats(QUEUE),"items":QUEUE})
            if path=="/api/records":
                rows=filtered(q); page=max(1,int(qval(q,"page",1)))
                size=min(100,max(1,int(qval(q,"size",20))))
                order=qval(q,"sort","name")
                rows.sort(key=lambda r:(r["company_name"] or "~").casefold() if order=="name" else r["city_normalized"])
                return self.json({"total":len(rows),"page":page,"size":size,"items":rows[(page-1)*size:page*size]})
            if path=="/api/export":
                rows=filtered(q); out=io.StringIO()
                w=csv.DictWriter(out,fieldnames=list(RECORDS[0]))
                w.writeheader(); w.writerows({k: ("'"+v if isinstance(v,str) and v.startswith(("=","+","@")) else v) for k,v in r.items()} for r in rows)
                b=out.getvalue().encode("utf-8-sig")
                self.send_response(200); self.send_header("Content-Type","text/csv; charset=utf-8")
                self.send_header("Content-Disposition",'attachment; filename="atlasgeo_filtered.csv"')
                self.send_header("Content-Length",str(len(b))); self.end_headers(); self.wfile.write(b); return
            if path=="/api/clusters":
                eps=float(qval(q,"eps",1)); minimum=int(qval(q,"min_samples",4))
                algorithm=qval(q,"algorithm","dbscan").lower()
                xi=float(qval(q,"xi",.05)); cluster_size=int(qval(q,"min_cluster_size",5))
                return self.json(cluster_result(eps,minimum,algorithm,xi,cluster_size))
            if path=="/api/experiments":
                return self.json(evaluate(qval(q,"algorithm","dbscan").lower()))
            if path=="/api/geocoding/export":
                body=(DATA/"geocoding_queue.csv").read_bytes()
                self.send_response(200); self.send_header("Content-Type","text/csv; charset=utf-8")
                self.send_header("Content-Disposition",'attachment; filename="geocoding_queue.csv"')
                self.send_header("Content-Length",str(len(body))); self.end_headers(); self.wfile.write(body); return
            if path=="/api/review":
                d=decisions(); return self.json([{**p,"decision":d.get(p["pair_id"],"pending")} for p in PAIRS])
            files={"/":"index.html","/style.css":"style.css","/app.js":"app.js","/favicon.svg":"favicon.svg"}
            if path not in files: return self.json({"error":"Not found"},404)
            f=WEB/files[path]; body=f.read_bytes()
            mime={".html":"text/html",".css":"text/css",".js":"application/javascript",".svg":"image/svg+xml"}[f.suffix]
            self.send_response(200); self.send_header("Content-Type",mime+"; charset=utf-8")
            self.send_header("Content-Length",str(len(body))); self.end_headers(); self.wfile.write(body)
        except RuntimeError as exc: self.json({"error":str(exc)},503)
        except (ValueError,TypeError) as exc: self.json({"error":str(exc)},400)
    def do_POST(self):
        if urlparse(self.path).path!="/api/review": return self.json({"error":"Not found"},404)
        try:
            if self.headers.get("Origin") not in (None,"http://127.0.0.1:"+str(self.server.server_port),"http://localhost:"+str(self.server.server_port)):
                return self.json({"error":"Origin not allowed"},403)
            n=int(self.headers.get("Content-Length","0"))
            if not 0<n<8192: return self.json({"error":"Invalid body"},400)
            data=json.loads(self.rfile.read(n)); pair=data.get("pair_id"); decision=data.get("decision")
            if pair not in BY_ID or decision not in ["same_entity","different_entity","pending"]: return self.json({"error":"Invalid review"},400)
            with db() as conn:
                if decision=="pending": conn.execute("DELETE FROM reviews WHERE pair_id=?",(pair,))
                else: conn.execute("INSERT OR REPLACE INTO reviews(pair_id,decision) VALUES (?,?)",(pair,decision))
            return self.json({"pair_id":pair,"decision":decision})
        except (ValueError,TypeError): self.json({"error":"Invalid body"},400)
