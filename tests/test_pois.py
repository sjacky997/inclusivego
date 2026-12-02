"""POI 資料契約：data/pois.json 必須與園方官方檔一致、座標落在底圖內。"""

from __future__ import annotations

import json
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
POIS = json.loads((ROOT / "data" / "pois.json").read_text(encoding="utf-8"))
OFFICIAL = json.loads((ROOT / "data" / "official" / "facilities.json").read_text(encoding="utf-8"))
MAP_W, MAP_H = 2678, 2190


class PoiContractTest(unittest.TestCase):
    def test_ids_unique(self):
        ids = [p["id"] for p in POIS["pois"]]
        self.assertEqual(len(ids), len(set(ids)))

    def test_counts_match_declared_groups(self):
        for g in POIS["groups"]:
            actual = sum(p["group"] == g["id"] for p in POIS["pois"])
            self.assertEqual(actual, g["count"], g["id"])

    def test_dining_is_eight(self):
        dining = [p for p in POIS["pois"] if p["group"] == "dining"]
        self.assertEqual(len(dining), 8)
        for p in dining:
            self.assertTrue(p["name"].strip())
            self.assertTrue(p["name_en"].strip())

    def test_toilets_merged_not_duplicated(self):
        """官方同一間廁所標記三次，合併後應為 19 點且座標不重複。"""
        toilets = [p for p in POIS["pois"] if p["group"] == "toilet"]
        self.assertEqual(len(toilets), 19)
        coords = [(p["x"], p["y"]) for p in toilets]
        self.assertEqual(len(coords), len(set(coords)))

    def test_barrier_free_matches_official(self):
        """凡標 barrier_free 的洗手間，官方檔必須確有無障礙標記。"""
        official = {
            re.sub(r"\s*\(Barrier-free\)$", "", x["name"]).replace(" Restroom", "")
            for x in OFFICIAL
            if x["subCategory"].lower() == "restroom_barrier_free"
        }
        for p in POIS["pois"]:
            if p["group"] != "toilet" or not p.get("barrier_free"):
                continue
            base = p["name_en"].replace(" Family Restroom", "").replace(" Restroom", "")
            self.assertIn(base, official, p["name_en"])

    def test_baby_care_matches_official(self):
        official = {
            re.sub(r"\s*Baby Care Room$", "", x["name"])
            for x in OFFICIAL
            if x["subCategory"].lower() == "baby_care_room"
        }
        for p in POIS["pois"]:
            if p["group"] != "toilet" or not p.get("baby_care"):
                continue
            base = p["name_en"].replace(" Family Restroom", "").replace(" Restroom", "")
            self.assertIn(base, official, p["name_en"])

    def test_coordinates_inside_basemap(self):
        for p in POIS["pois"]:
            self.assertTrue(0 < p["x"] < MAP_W, p["id"])
            self.assertTrue(0 < p["y"] < MAP_H, p["id"])

    def test_area_values(self):
        for p in POIS["pois"]:
            self.assertIn(p["area"], {"海濱樂園", "高峰樂園"}, p["id"])


if __name__ == "__main__":
    unittest.main()
