import unittest
from copy import deepcopy
from model import fit, summarize, distance_matrix, configurations, ALGORITHMS, available_algorithms, pareto_flags
from geocoding import apply_queue, read, DATA, import_candidates
from server import evaluate, cluster_result, overview, POINTS, QUEUE, LOCATIONS

class V3(unittest.TestCase):
    def test_seed_and_queue(self):
        original=read(DATA/"morocco_real_estate_master.csv")
        records=apply_queue(original,QUEUE)
        self.assertEqual(len(records),170)
        self.assertEqual(overview()["geocoding"],{"total":56,"approved":0,"candidate":0,"pending":56,"rejected":0})
        self.assertEqual(len(LOCATIONS),114)
        self.assertEqual(sum(x["geocode_review_status"]=="candidate" for x in POINTS),0)
    def test_approval_requires_evidence(self):
        base=read(DATA/"morocco_real_estate_master.csv")
        approved=dict(QUEUE[0],latitude="34",longitude="-6",geocode_evidence_url="https://example.invalid/evidence",geocode_method="authorized_address_geocoder",geocode_review_status="approved_source_match",geocode_review_note="synthetic test ONLY",geocode_review_date="2026-12-24")
        self.assertEqual(sum(bool(x["latitude"]) for x in apply_queue(base,[approved])),115)
        for key,value in [("latitude","NaN"),("longitude","0"),("geocode_evidence_url",""),("geocode_method","city_centroid"),("geocode_review_note",""),("address_reported","altered"),("geocode_review_date","")]:
            with self.subTest(key=key):
                invalid=dict(approved,**{key:value})
                with self.assertRaises(ValueError): apply_queue(base,[invalid])

    def test_candidate_import_is_not_approval(self):
        q=next(x for x in QUEUE if x["geocode_review_status"]=="pending")
        src=dict(q,latitude="34",longitude="-6",geocode_evidence_url="https://example.com/office", geocode_method="authorized_address_geocoder")
        imported=import_candidates([q],[src])
        self.assertEqual(imported[0]["geocode_review_status"],"candidate")
        rows=apply_queue(read(DATA/"morocco_real_estate_master.csv"),imported)
        self.assertFalse(next(r for r in rows if r["record_id"]==q["record_id"])["latitude"])

    def test_metrics(self):
        d=distance_matrix(((0,0),(0,.001),(0,1),(0,1.001),(0,4)))
        r=summarize([0,0,1,1,-1],d)
        self.assertEqual(r["noise_pct"],20)
        self.assertEqual(r["clustered_pct"],80)
        self.assertEqual(r["silhouette_n"],4)
        self.assertGreater(r["silhouette"],.9)
        self.assertIsNone(summarize([-1]*5,d)["silhouette"])
        self.assertIsNone(summarize([],[])["noise_pct"])

    def test_models(self):
        for name in ALGORITHMS:
            with self.subTest(model=name):
                self.assertEqual(len(configurations(name)),15)
                if not available_algorithms()[name]: continue
                result=cluster_result(1,4,name)
                self.assertEqual(len(result["points"]),114)
                self.assertEqual(result["total"],result["clustered"]+result["noise"])
                self.assertAlmostEqual(result["noise_pct"]+result["clustered_pct"],100,places=2)
                self.assertTrue(all(type(p["cluster"]) is int for p in result["points"]))
                self.assertEqual(len(fit([],name)[0]),0)

    def test_experiments(self):
        rows=evaluate("all")
        self.assertEqual(len(rows),15*sum(available_algorithms().values()))
        self.assertTrue(any(r["pareto"] for r in rows))
        self.assertTrue(all(r["total"]==114 for r in rows))

    def test_pareto(self):
        rows=[{"silhouette":.95,"clustered_pct":10},{"silhouette":.8,"clustered_pct":80},{"silhouette":.7,"clustered_pct":50},{"silhouette":None,"clustered_pct":100}]
        self.assertEqual([r["pareto"] for r in pareto_flags(rows)],[True,True,False,False])

if __name__=="__main__": unittest.main()
