"""Offline tests for watsons_mcp — parse recorded fixtures only, no network."""
from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from watsons_mcp import parse as P  # noqa: E402

FX = Path(__file__).resolve().parent / "fixtures"


def _load(name: str):
    return (FX / name).read_text(encoding="utf-8")


def _load_json(name: str):
    return json.loads(_load(name))


def test_search_sitemap_sampuan():
    res = P.parse_product_sitemap(_load("sitemap-product.xml"), "şampuan", limit=10)
    assert res["total_matches"] == 15
    assert res["count"] == 10
    assert all(p["code"].startswith("BP_") for p in res["products"])
    assert all("sampuan" in P.tr_fold(p["name"]) for p in res["products"])
    assert res["products"][0]["url"].startswith("https://www.watsons.com.tr/")


def test_search_sitemap_nomatch():
    res = P.parse_product_sitemap(_load("sitemap-product.xml"), "zzzzqqqx", limit=10)
    assert res["total_matches"] == 0
    assert res["products"] == []


def test_search_sitemap_turkish_insensitive():
    a = P.parse_product_sitemap(_load("sitemap-product.xml"), "ŞAMPUAN", limit=50)
    b = P.parse_product_sitemap(_load("sitemap-product.xml"), "sampuan", limit=50)
    assert a["total_matches"] == b["total_matches"] == 15


def test_category_sitemap():
    res = P.parse_category_sitemap(_load("sitemap-category.xml"))
    assert res["total"] == 18  # fixture's first 25 sitemap URLs: 18 categories + 7 brands
    assert res["count"] == 18
    assert res["top_levels"]
    assert all(c["code"] and c["url"] and c["name"] for c in res["categories"])
    assert all(c["url"].startswith("https://www.watsons.com.tr/") for c in res["categories"])


def test_category_sitemap_top_filter():
    res = P.parse_category_sitemap(_load("sitemap-category.xml"), top="kisisel-bakim")
    assert res["total"] >= 1
    assert all(c["top_level"] == "kisisel-bakim" for c in res["categories"])


def test_listing_makyaj():
    res = P.parse_listing_html(_load("listing-makyaj.html"))
    assert res["total"] == 3544
    assert res["count"] == 3
    first = res["products"][0]
    assert first["name"] == "Revolution Advent Calendar 2026"
    assert first["code"] == "BP_1523207"
    assert first["price_try"] == 3499.90
    assert first["price_formatted"] == "3.499,90 ₺"
    assert first["image_url"] and first["image_url"].startswith("https://media.watsons.com.tr/")
    assert all(p["price_try"] and p["price_try"] > 0 for p in res["products"])
    assert all(p["url"].startswith("https://www.watsons.com.tr/") for p in res["products"])


def test_listing_prices_parse():
    assert P.parse_price_try("3.499,90") == 3499.90
    assert P.parse_price_try("69,00") == 69.0
    assert P.parse_price_try("1.049,90") == 1049.90
    assert P.parse_price_try("nonsense") is None


def test_product_detail_full():
    d = P.parse_product_detail(_load_json("product-full.json"))
    assert d["code"] == "BP_1491427"
    assert "Anua" in d["name"]
    assert d["brand"] == "ANUA"
    assert d["price_try"] == 1199.9
    assert d["price_formatted"] == "1.199,90 ₺"
    assert d["stock_status"] == "inStock"
    assert d["in_stock"] is True
    assert d["stock_level"] == 1259
    assert d["categories"]
    assert "Tonikler" in [c["name"] for c in d["categories"]]
    assert d["description"]
    assert d["images"]
    assert "ean" in d


def test_product_detail_basic():
    d = P.parse_product_detail(_load_json("product-basic.json"))
    assert d["code"] == "BP_1274042"
    assert d["price_try"] == 559.0


def test_reviews():
    res = P.parse_reviews(_load_json("reviews.json"), "BP_1274042")
    assert res["code"] == "BP_1274042"
    assert res["total"] == 158
    assert res["average_rating"] and 4.0 <= res["average_rating"] <= 5.0
    first = res["reviews"][0]
    assert first["alias"] == "Mehtap"
    assert first["rating"] == 5.0
    assert first["comment"]
    assert first["date"].startswith("2022-12-09")


def test_stores_all():
    res = P.parse_stores(_load_json("stores.json"), limit=5)
    assert res["total"] == 541
    assert res["count"] == 5
    assert "Ankara" in res["cities"]
    first = res["stores"][0]
    assert first["name"] == "KIZILAY 108"
    assert first["city"] == "Ankara"
    assert first["latitude"] and first["longitude"]
    assert first["phone"]
    assert first["opening_hours"]


def test_stores_city_filter():
    res = P.parse_stores(_load_json("stores.json"), city="Ankara", limit=50)
    assert res["count"] >= 1
    assert all(s["city"] == "Ankara" for s in res["stores"])
    none = P.parse_stores(_load_json("stores.json"), city="zzzzqqqx", limit=50)
    assert none["count"] == 0


def test_brands_homepage():
    res = P.parse_brands(_load("sitemap-category.xml"))
    assert res["total"] == 7  # fixture's first 25 sitemap URLs: 7 brands
    assert all(b["code"] and b["url"] for b in res["brands"])
    maybelline = [b for b in res["brands"] if b["name"] == "Maybelline"]
    assert maybelline and maybelline[0]["code"] == "1896"
    filtered = P.parse_brands(_load("sitemap-category.xml"), query="maybelline")
    assert filtered["total"] == 1
    assert filtered["brands"][0]["name"] == "Maybelline"


def test_category_detail():
    d = P.parse_category_detail(_load_json("category-100.json"))
    assert d["code"] == "100"
    assert d["name"] == "Makyaj"
