"""從園方官方地圖資料整理出 data/pois.json（餐飲＋洗手間）。

輸入（原樣保存在 data/official/，皆取自 https://map.oceanpark.com.hk/assets/data/）：
  dining.json      8 間餐廳，欄位 name/x/y/region/price_range/tags
  facilities.json  49 筆洗手間／無障礙洗手間／育嬰室／家庭洗手間

處理：
  1. 餐廳：英文名對照官方中文名（見 DINING_ZH），保留座標、區域、價位、三個標籤。
  2. 洗手間：官方把同一間廁所標記三次（restroom / restroom_barrier_free /
     baby_care_room），座標完全相同。這裡按地點合併成 19 點，把
     「有無障礙廁格」「有育嬰室」「家庭洗手間」變成屬性，避免地圖上疊三層。
  3. 區域：餐廳用官方 region；洗手間官方沒有 region，用官方分區界線
     （x > 1068 屬高峰樂園，見官方 chunk 的 pixelX/(5410/2678) > 1068）。

執行：python3 scripts/build_pois.py
輸出：data/pois.json（build_map.py 的唯一 POI 來源）
"""

from __future__ import annotations

import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC_DINING = ROOT / "data" / "official" / "dining.json"
SRC_FACILITIES = ROOT / "data" / "official" / "facilities.json"
OUT = ROOT / "data" / "pois.json"

# 官方繁體中文名（取自 oceanpark.com.hk/tc/ 各餐廳頁面標題）
DINING_ZH = {
    "tuxedosrestaurant": "冰極餐廳",
    "clubpanda": "熊貓薈",
    "aquacitybakery": "水都餅店",
    "neptunesrestaurant": "海龍王餐廳",
    "gingergrill": "爐炭燒",
    "thebayviewrestaurant": "灣景餐廳",
    "mcdonaldsrestaurant": "麥當勞",
    "cafeocean": "海洋冰室",
}

PRICE = {"100andunder": "$100 以下", "100-200": "$100–200", "200plus": "$200 以上"}

TAGS = {
    "western": "西式",
    "hong_kong_style": "港式",
    "chinese": "中菜",
    "international": "國際",
    "fine_signature_dining": "星級餐飲",
    "table_service": "餐桌服務",
    "self_service": "自助",
    "fast_food": "快餐",
    "kids_meal": "兒童餐",
    "halal_food": "清真",
    "vegetarian_food": "素食",
    "barkery": "烘焙",
    "food_kiosks": "小食亭",
    "bars_&_lounges": "酒吧",
}

# 洗手間所在地點的中文名（對應官方設施名前面的地點）
PLACE_ZH = {
    "Grand Aquarium": "海洋奇觀",
    "Thrill Mountain": "動感天地",
    "Car Park": "停車場",
    "Ticketing Counter": "售票處",
    "Main Entrance": "正門入口",
    "Aqua City Bakery": "水都餅店",
    "Aqua City Lagoon": "夢幻水都",
    "Old Hong Kong": "香港老大街",
    "Panda Café": "熊貓咖啡室",
    "Whiskers Theatre": "威威劇場",
    "Whiskers Harbour": "威威天地",
    "Tuxedos Restaurant": "冰極餐廳",
    "Summit Plaza": "高峰廣場",
    "Dolphin Explorations": "海豚探秘",
    "The Summit Cable Car": "高峰纜車站",
    "McDonalds Restaurant": "麥當勞",
    "McDonald's Restaurant": "麥當勞",
    "Ferris Wheel": "摩天輪",
    "The Bayview Restaurant": "灣景餐廳",
    "The Rapids": "熱帶激流",
}

AREA = {"waterfront": "海濱樂園", "summit": "高峰樂園"}


def dining_pois() -> list[dict]:
    out = []
    for item in json.loads(SRC_DINING.read_text(encoding="utf-8")):
        key = item["api_key"]
        name = DINING_ZH.get(key)
        if not name:
            raise SystemExit(f"未對照中文名的餐廳：{key}（{item['name']}）")
        tags = [TAGS[t] for t in item.get("tags", []) if t in TAGS][:3]
        out.append({
            "id": f"dining-{key}",
            "group": "dining",
            "name": name,
            "name_en": item["name"],
            "x": item["x"],
            "y": item["y"],
            "area": AREA[item["region"]],
            "price": PRICE.get(item.get("price_range"), ""),
            "tags": tags,
        })
    return out


def toilet_pois() -> list[dict]:
    raw = json.loads(SRC_FACILITIES.read_text(encoding="utf-8"))
    bases: dict[str, dict] = {}

    for item in raw:
        name = item["name"]
        sub = item["subCategory"].lower()
        barrier = sub == "restroom_barrier_free"
        baby = sub == "baby_care_room"
        family = sub == "family_restroom"

        base = re.sub(r"\s*\(Barrier-free\)$", "", name)
        base = re.sub(r"\s*(Baby Care Room|Family Restroom|Restroom)$", "", base)

        rec = bases.setdefault(base, {
            "x": item["x"], "y": item["y"],
            "barrier_free": False, "baby_care": False, "family": False,
        })
        rec["barrier_free"] |= barrier
        rec["baby_care"] |= baby
        rec["family"] |= family

    out = []
    for base, rec in bases.items():
        place = PLACE_ZH.get(base, base)
        suffix = "家庭洗手間" if rec["family"] else "洗手間"
        out.append({
            "id": "toilet-" + re.sub(r"[^a-z0-9]+", "-", base.lower()).strip("-"),
            "group": "toilet",
            "name": place + suffix,
            "name_en": base + (" Family Restroom" if rec["family"] else " Restroom"),
            "x": rec["x"],
            "y": rec["y"],
            "area": "高峰樂園" if rec["x"] > 1068 else "海濱樂園",
            "barrier_free": rec["barrier_free"],
            "baby_care": rec["baby_care"],
            "family": rec["family"],
        })

    out.sort(key=lambda p: (p["area"], p["name"]))
    unnamed = [b for b in bases if b not in PLACE_ZH]
    if unnamed:
        print("[注意] 以下洗手間沒有中文地點名，已沿用英文：", ", ".join(unnamed))
    return out


def main() -> None:
    pois = toilet_pois() + dining_pois()
    payload = {
        "version": "2026.12.2",
        "source": "海洋公園官方地圖站 assets/data/dining.json、facilities.json（座標系 2678×2190）",
        "note": "洗手間由官方三種標記（洗手間／無障礙／育嬰室）合併；無障礙與育嬰室為園方地圖標示，未經現場核實。",
        "groups": [
            {"id": "dining", "name": "餐飲", "color": "#B03A6E", "count": sum(p["group"] == "dining" for p in pois)},
            {"id": "toilet", "name": "洗手間", "color": "#2D6BB5", "count": sum(p["group"] == "toilet" for p in pois)},
        ],
        "pois": pois,
    }
    OUT.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"已生成 {OUT.name}：餐飲 {payload['groups'][0]['count']}、洗手間 {payload['groups'][1]['count']}，共 {len(pois)} 點")


if __name__ == "__main__":
    main()
