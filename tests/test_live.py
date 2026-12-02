"""Live tests for watsons_mcp — hit the real site/API (read-only, polite).

Run with:  python -m pytest tests/test_live.py -v
Skipped automatically when the site is unreachable (bot wall / network).
"""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from watsons_mcp import http as H  # noqa: E402
from watsons_mcp import parse as P  # noqa: E402


def _live_or_skip():
    try:
        H.product_detail("BP_1274042")
    except H.WatsonsError as e:
        pytest.skip(f"watsons API unreachable: {e}")


def test_live_search_sitemap():
    _live_or_skip()
    res = P.parse_product_sitemap(H.fetch_product_sitemap(), "şampuan", limit=10)
    assert res["total_matches"] > 100  # 360 on 2026-12-02
    assert res["count"] == 10
    assert all(p["code"].startswith("BP_") for p in res["products"])


def test_live_search_nomatch():
    _live_or_skip()
    res = P.parse_product_sitemap(H.fetch_product_sitemap(), "zzzzqqqx", limit=10)
    assert res["total_matches"] == 0


def test_live_product_detail():
    _live_or_skip()
    d = P.parse_product_detail(H.product_detail("BP_1491427"))
    assert d["code"] == "BP_1491427"
    assert "Anua" in d["name"]
    assert d["price_try"] and d["price_try"] > 0
    assert d["stock_status"] == "inStock"
    assert d["categories"]


def test_live_product_detail_by_url():
    _live_or_skip()
    d = P.parse_product_detail(
        H.product_detail("https://www.watsons.com.tr/loreal-paris-telescopic-maskara-gold-black/p/BP_1274042")
    )
    assert d["code"] == "BP_1274042"
    assert d["price_try"] == 559.0


def test_live_reviews():
    _live_or_skip()
    res = P.parse_reviews(H.product_reviews("BP_1274042", 5), "BP_1274042")
    assert res["total"] > 0
    assert res["average_rating"] and 1.0 <= res["average_rating"] <= 5.0
    assert res["reviews"][0]["comment"]


def test_live_category_products():
    _live_or_skip()
    res = P.parse_listing_html(H.fetch_listing_html("/makyaj/c/100"))
    assert res["total"] and res["total"] > 3000  # 3,544 on 2026-12-02
    assert res["count"] == 28
    assert res["products"][0]["name"] == "Revolution Advent Calendar 2026"
    assert res["products"][0]["price_try"] == 3499.90
    assert all(p["price_try"] and p["price_try"] > 0 for p in res["products"])


def test_live_brand_products():
    _live_or_skip()
    res = P.parse_listing_html(H.fetch_listing_html("/flormar/b/3193"))
    assert res["count"] == 28
    assert all(p["price_try"] and p["price_try"] > 0 for p in res["products"])


def test_live_categories():
    _live_or_skip()
    res = P.parse_category_sitemap(H.fetch_category_sitemap())
    assert res["total"] > 800  # 834 on 2026-12-02
    assert "makyaj" in res["top_levels"]


def test_live_brands():
    _live_or_skip()
    res = P.parse_brands(H.fetch_category_sitemap())
    assert res["total"] > 400  # 497 on 2026-12-02
    names = [b["name"] for b in res["brands"]]
    assert "Flormar" in names


def test_live_stores():
    _live_or_skip()
    body = H.stores()
    assert body["total"] == 541
    res = P.parse_stores(body, city="Ankara", limit=5)
    assert res["count"] == 5
    assert all(s["city"] == "Ankara" for s in res["stores"])


def test_live_health():
    _live_or_skip()
    h = H.health_check()
    assert h["status"] == "ok", h
