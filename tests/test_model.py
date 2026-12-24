import unittest
from model import dbscan, summarize, haversine
from server import overview, cluster_result, filtered, RECORDS, PAIRS
class Tests(unittest.TestCase):
    def test_haversine(self):
        self.assertAlmostEqual(haversine((0,0),(0,1)),111.195,places=2)
    def test_dbscan(self):
        pts=[(33.50,-7.6),(33.5001,-7.6001),(33.5002,-7.6002),(35.7,-5.8)]
        labels,dist=dbscan(pts,1,3)
        self.assertEqual(labels,[0,0,0,-1])
        self.assertEqual(summarize(labels,dist)["noise"],1)
    def test_data(self):
        d=overview()
        self.assertEqual(d["dataset_mode"],"synthetic_demo")
        self.assertEqual(d["records"],170)
        self.assertEqual(d["city_count"],7)
        self.assertEqual(d["geolocated"],114)
        self.assertEqual(d["candidates"],3)
        self.assertEqual(d["verified_licenses"],0)
    def test_provenance(self):
        self.assertEqual(len({r["record_id"] for r in RECORDS}),len(RECORDS))
        self.assertTrue(all(r["source_url"].startswith("https://example.invalid/") for r in RECORDS))
        self.assertTrue(all(r["source_verification_status"]=="synthetic_demo" for r in RECORDS))
        self.assertTrue(all(bool(r["latitude"])==bool(r["longitude"]) for r in RECORDS))
    def test_model_counts(self):
        r=cluster_result(1,4)
        self.assertEqual(len(r["points"]),114)
        self.assertEqual(r["noise"]+r["clustered"],114)
        self.assertEqual(sum(r["cluster_sizes"].values()),r["clustered"])
if __name__=="__main__": unittest.main()
