"""MCP server: unofficial read-only access to Watsons (watsons.com.tr) —
Türkiye's #2 health & beauty / personal-care retail chain (500 stores
in 71 cities, 500th store opened July 2026, AS Watson Group): product
search, full product detail, reviews, category and brand listings,
the category directory, the brand directory, price statistics and
the store locator."""
from __future__ import annotations

import json
import statistics
from datetime import datetime, timezone

from mcp.server.fastmcp import FastMCP

from . import http as _http
from . import parse as _P

mcp = FastMCP("watsons-mcp")

INSTRUCTIONS = """\
Unofficial read-only MCP server for Watsons (www.watsons.com.tr) — \
Türkiye's #2 health & beauty / personal-care retail chain (500 \
stores in 71 cities): product search \
(watsons_search_products), full product detail \
(watsons_get_product), product reviews (watsons_product_reviews), \
one category's products (watsons_category_products), the full \
category directory (watsons_list_categories), the brand directory \
(watsons_list_brands), one brand's products \
(watsons_brand_products), price statistics over a category \
(watsons_price_stats) and the store locator (watsons_list_stores). \
Data comes from the storefront's own public OCC API \
(api.watsons.com.tr) and its official sitemaps plus server-rendered \
listing pages. Two honest limits, both verified live 2026-12-02: \
the site's own search index is down (its Solr product collection is \
missing, so the live /arama page renders zero cards) — search \
therefore matches keywords against the official product sitemap \
(8,325 products) and returns names/codes/URLs without prices (use \
watsons_get_product for a price); and category/brand listings show \
the first page only (28 products — the server-rendered page ignores \
?page= and ?sort=). Prices are live TRY shelf prices and move with \
campaigns. No login, no API key. Read-only; requests are spaced \
~1.5s apart and the storefront's Akamai wall is handled with \
fingerprint rotation + retries. \
Built by Mohammad Abbasi (mohammad-abbasi-sh) — \
https://almanibama.ir · https://mabbasi.ir — Turkey MCP factory.\
"""

_SOURCE = "www.watsons.com.tr"
_DISCLAIMER = (
    "Unofficial read-only Watsons data from the store's public API, "
    "sitemaps and listing pages; verify prices and availability on "
    "the official site before buying — prices move with campaigns."
)


def _envelope() -> dict:
    return {
        "fetched_at": datetime.now(timezone.utc).isoformat(),
        "source": _SOURCE,
        "disclaimer": _DISCLAIMER,
    }


def _ok(payload: dict) -> str:
    return json.dumps({**_envelope(), **payload}, ensure_ascii=False)


def _err(e: Exception) -> str:
    return _ok({"error": str(e)})


def _limit(limit: int) -> int:
    try:
        limit = int(limit)
    except (TypeError, ValueError):
        limit = 10
    return max(1, min(limit, 50))


@mcp.tool()
def watsons_search_products(query: str, limit: int = 10) -> str:
    """Search Watsons products by keyword (Turkish).

    query: e.g. "şampuan" (shampoo), "ruj", "güneş kremi" (all words
    must match, Turkish-insensitive). limit: how many matches to
    return (1-50, default 10). Returns each match's name, BP product
    code and URL. NOTE: the site's own search index is down, so this
    matches against the official product sitemap (8,325 products) and
    does NOT include prices — use watsons_get_product for a price. A
    nonsense query returns zero matches."""
    try:
        query = (query or "").strip()
        if not query:
            raise ValueError("query must not be empty")
        res = _P.parse_product_sitemap(_http.fetch_product_sitemap(), query, _limit(limit))
        return _ok(res)
    except (ValueError, _http.WatsonsError) as e:
        return _err(e)


@mcp.tool()
def watsons_get_product(product: str) -> str:
    """Full detail of one Watsons product.

    product: the BP product code, e.g. "BP_1491427", or a full
    watsons.com.tr product URL (find one with
    watsons_search_products first). Returns name, brand, shelf price
    in TRY, stock level/status, rating, review count, EAN, categories,
    description, image URLs, variants and promotions."""
    try:
        value = (product or "").strip()
        if not value:
            raise ValueError("product must not be empty")
        return _ok(_P.parse_product_detail(_http.product_detail(value)))
    except (ValueError, _http.WatsonsError) as e:
        return _err(e)


@mcp.tool()
def watsons_product_reviews(product: str, limit: int = 10) -> str:
    """Reviews of one Watsons product.

    product: the BP product code, e.g. "BP_1274042", or a full
    watsons.com.tr product URL. limit: how many reviews to return
    (1-50, default 10). Returns the total review count, the average
    rating and the review list (rating, headline, comment, reviewer
    alias, date)."""
    try:
        value = (product or "").strip()
        if not value:
            raise ValueError("product must not be empty")
        res = _P.parse_reviews(_http.product_reviews(value, _limit(limit)), _http._norm_code(value))
        res["reviews"] = res["reviews"][: _limit(limit)]
        return _ok(res)
    except (ValueError, _http.WatsonsError) as e:
        return _err(e)


@mcp.tool()
def watsons_category_products(category: str, limit: int = 10) -> str:
    """Products of one Watsons category (first page, 28 products).

    category: a category path from watsons_list_categories, e.g.
    "/makyaj/c/100" (Makyaj), or a full watsons.com.tr category URL.
    limit: how many of the page to return (1-28, default 10). Returns
    the category total, each product's name, BP code, URL, shelf price
    in TRY, rating and review count. NOTE: only the first page is
    ever rendered — the site ignores ?page= and ?sort= server-side."""
    try:
        value = (category or "").strip()
        if not value:
            raise ValueError("category must not be empty")
        res = _P.parse_listing_html(_http.fetch_listing_html(value))
        res["products"] = res["products"][: _limit(limit)]
        res["count"] = len(res["products"])
        res["category"] = value
        return _ok(res)
    except (ValueError, _http.WatsonsError) as e:
        return _err(e)


@mcp.tool()
def watsons_list_categories(top: str | None = None) -> str:
    """Watsons' full category directory (834 categories).

    top: optional first path segment to filter by, e.g. "makyaj",
    "cilt-bakim", "sac-bakim". Returns each category's Turkish name,
    full path, code and URL. Use a category's path with
    watsons_category_products. No arguments lists all categories."""
    try:
        res = _P.parse_category_sitemap(_http.fetch_category_sitemap(), top)
        return _ok(res)
    except (ValueError, _http.WatsonsError) as e:
        return _err(e)


@mcp.tool()
def watsons_list_brands(query: str | None = None) -> str:
    """Watsons' brand directory (497 brands).

    query: optional substring to filter brand names, e.g. "loreal"
    (Turkish-insensitive). Returns each brand's name, slug, numeric
    code and URL. Use a brand's path with watsons_brand_products. No
    arguments lists all brands."""
    try:
        res = _P.parse_brands(_http.fetch_category_sitemap(), query)
        return _ok(res)
    except (ValueError, _http.WatsonsError) as e:
        return _err(e)


@mcp.tool()
def watsons_brand_products(brand: str, limit: int = 10) -> str:
    """Products of one Watsons brand (first page, 28 products).

    brand: a brand path from watsons_list_brands, e.g.
    "/flormar/b/3193" (Flormar), or a full watsons.com.tr brand URL.
    limit: how many of the page to return (1-28, default 10). Returns
    the brand total, each product's name, BP code, URL, shelf price in
    TRY, rating and review count. NOTE: only the first page is ever
    rendered — the site ignores ?page= and ?sort= server-side."""
    try:
        value = (brand or "").strip()
        if not value:
            raise ValueError("brand must not be empty")
        res = _P.parse_listing_html(_http.fetch_listing_html(value))
        res["products"] = res["products"][: _limit(limit)]
        res["count"] = len(res["products"])
        res["brand"] = value
        return _ok(res)
    except (ValueError, _http.WatsonsError) as e:
        return _err(e)


@mcp.tool()
def watsons_list_stores(city: str | None = None, limit: int = 20) -> str:
    """Watsons stores in Türkiye (541 stores).

    city: optional Turkish city name to filter by, e.g. "İstanbul",
    "Ankara", "İzmir" (substring match, Turkish-insensitive).
    limit: how many stores to return (1-50, default 20). Returns each
    store's name, city, district, address, phone, latitude/longitude
    and opening hours per weekday — plus the full list of cities the
    locator covers."""
    try:
        res = _P.parse_stores(_http.stores(), city, _limit(limit))
        return _ok(res)
    except (ValueError, _http.WatsonsError) as e:
        return _err(e)


@mcp.tool()
def watsons_price_stats(category: str) -> str:
    """Price statistics for one Watsons category (first page).

    category: a category path from watsons_list_categories, e.g.
    "/makyaj/c/100". Returns the category total, the number of
    products analysed (up to 28), min / median / mean / max shelf
    price in TRY, the cheapest and most expensive product, and how
    many have a rating. Use it to answer "how much does X cost at
    Watsons?" without paging through listings."""
    try:
        value = (category or "").strip()
        if not value:
            raise ValueError("category must not be empty")
        res = _P.parse_listing_html(_http.fetch_listing_html(value))
        products = res["products"]
        prices = [p["price_try"] for p in products if p["price_try"] is not None]
        if not products:
            return _ok({
                "category": value, "total": res["total"],
                "analysed": 0, "note": "no products found on this listing page",
            })
        rated = [p for p in products if p["rating"] is not None]
        out: dict = {
            "category": value,
            "total": res["total"],
            "analysed": len(products),
        }
        if prices:
            out.update({
                "min_try": min(prices),
                "median_try": round(statistics.median(prices), 2),
                "mean_try": round(statistics.mean(prices), 2),
                "max_try": max(prices),
                "cheapest": min(products, key=lambda p: p["price_try"] or 1e18)["name"],
                "most_expensive": max(products, key=lambda p: p["price_try"] or 0)["name"],
            })
        out["rated_count"] = len(rated)
        return _ok(out)
    except (ValueError, _http.WatsonsError) as e:
        return _err(e)


@mcp.tool()
def watsons_health() -> str:
    """Check whether Watsons is reachable right now.

    Returns status ok (HTTP 200), blocked (HTTP 403/429 — Akamai bot
    wall or rate limit) or error, plus the HTTP status and the probed
    URL. One polite probe of the OCC API plus the homepage; it fetches
    no product detail."""
    return _ok(_http.health_check())


def main() -> None:
    mcp.run()


if __name__ == "__main__":
    import sys

    sys.exit(main())
