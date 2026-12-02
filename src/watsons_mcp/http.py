"""HTTP layer for watsons_mcp — Watsons (watsons.com.tr), Türkiye's
#2 health & beauty / personal-care retail chain (500 stores in 71
cities, 500th store opened July 2026, AS Watson Group).

The storefront is a SAP Commerce Cloud (Spartacus) app. All catalogue
data comes from its public OCC API — no login, no API key (verified
live 2026-12-02):

- OCC base: https://api.watsons.com.tr/api/v2/wtctr-spa
  (the /api/v2/ prefix is in the site's own JS bundle; the default
  /occ/v2/ prefix 404s — "Not found")
- Product detail: GET /products/<BP_code>?fields=FULL
- Reviews:        GET /products/<BP_code>/reviews
- Stores:         GET /stores (541 stores, paginated)
- Category:       GET /catalogs/wtctrProductCatalog/Online/categories/<id>

Two things do NOT work on the live site itself (verified 2026-12-02,
both via OCC and in a real browser):
- Product search: /products/search returns totalResults 0 for every
  query; /products/suggestions 400s with SolrError "Collection not
  found: master_wtctr_Product_flip". The live /arama?q= page renders
  zero product cards. Search is therefore served from the official
  product sitemap instead (see parse.parse_product_sitemap).
- Category/brand listings: the SSR HTML renders the first page only
  (28 cards with prices); ?page= and ?sort= are ignored server-side
  (page 1 and page 2 return identical cards) — listings are page-1
  only, and paging is client-side via the broken Solr search.

Transport: www.watsons.com.tr answers plain curl with HTTP 403
(Akamai) but answers curl-cffi chrome131 impersonation with HTTP
200 — intermittently: 403 / connection-RST clusters happen, so every
HTML fetch rotates fingerprints and retries. The OCC API host
(api.watsons.com.tr) is stable. Requests are kept gentle (one at a
time, ~1.5s apart) and read-only.
"""
from __future__ import annotations

import gzip
import time
from urllib.parse import quote

from curl_cffi import requests as _r

OCC_BASE = "https://api.watsons.com.tr/api/v2/wtctr-spa"
SITE_BASE = "https://www.watsons.com.tr"
SITEMAP_PRODUCT = SITE_BASE + "/api/v2/wtctr/sitemaps/Product-tr_TR-TRY"
SITEMAP_CATEGORY = SITE_BASE + "/api/v2/wtctr/sitemaps/Category-tr_TR-TRY"
TIMEOUT = 60.0
MIN_INTERVAL = 1.5  # seconds between requests — be polite (Akamai is twitchy)
MAX_ATTEMPTS = 4  # fingerprint rotation + retry on 403/429/RST

_HEADERS = {
    "Accept-Language": "tr-TR,tr;q=0.9,en;q=0.8",
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,application/json;q=0.8,*/*;q=0.7",
    "Referer": "https://www.watsons.com.tr/",
}
_JSON_HEADERS = {
    "Accept-Language": "tr-TR,tr;q=0.9,en;q=0.8",
    "Accept": "application/json",
    "Referer": "https://www.watsons.com.tr/",
}
_PROFILES = ("chrome131", "chrome120", "safari17_0", "edge101")
_profile_idx = 0  # sticky: profile that last succeeded
_last_fetch = 0.0


class WatsonsError(RuntimeError):
    pass


def _request(url: str, headers: dict, timeout: float = TIMEOUT):
    """GET with fingerprint rotation.

    Starts at the sticky profile, retries with the next profile on
    HTTP 403/429 or a transport error, then returns the last response
    (so the caller raises the specific 403/429 error) or raises a
    network error if every attempt failed at the transport.
    """
    global _profile_idx
    last_exc: Exception | None = None
    for k in range(MAX_ATTEMPTS):
        profile = _PROFILES[(_profile_idx + k) % len(_PROFILES)]
        try:
            resp = _r.get(url, impersonate=profile, headers=headers, timeout=timeout)
        except Exception as e:  # noqa: BLE001 — transport failure, retry
            last_exc = e
            time.sleep(1.0 + k)
            continue
        if resp.status_code in (403, 429):
            if k + 1 < MAX_ATTEMPTS:
                time.sleep(1.0 + k)
                continue
            return resp
        _profile_idx = (_profile_idx + k) % len(_PROFILES)
        return resp
    raise WatsonsError(f"network error fetching {url}: {last_exc}")


def _get_resp(url: str, headers: dict | None = None, timeout: float = TIMEOUT):
    """Rate-limited GET returning the raw response (no status checks)."""
    global _last_fetch
    wait = MIN_INTERVAL - (time.monotonic() - _last_fetch)
    if wait > 0:
        time.sleep(wait)
    try:
        resp = _request(url, headers or _HEADERS, timeout=timeout)
    finally:
        _last_fetch = time.monotonic()
    return resp


def _get_json(url: str) -> dict | list:
    resp = _get_resp(url, _JSON_HEADERS)
    if resp.status_code == 403:
        raise WatsonsError(
            "watsons.com.tr refused the request (HTTP 403, bot wall) — try again later"
        )
    if resp.status_code == 429:
        raise WatsonsError(
            "watsons.com.tr rate-limited the request (HTTP 429) — try again later"
        )
    if resp.status_code == 404:
        raise WatsonsError(f"not found (HTTP 404): {url}")
    if resp.status_code != 200:
        raise WatsonsError(f"unexpected HTTP {resp.status_code} fetching {url}")
    try:
        return resp.json()
    except ValueError as e:
        raise WatsonsError(f"non-JSON response from {url}") from e


def _get_html(url: str) -> str:
    resp = _get_resp(url, _HEADERS, timeout=90.0)
    if resp.status_code == 403:
        raise WatsonsError(
            "watsons.com.tr refused the request (HTTP 403, bot wall) — try again later"
        )
    if resp.status_code == 429:
        raise WatsonsError(
            "watsons.com.tr rate-limited the request (HTTP 429) — try again later"
        )
    if resp.status_code == 404:
        raise WatsonsError(f"page not found (HTTP 404): {url}")
    if resp.status_code != 200:
        raise WatsonsError(f"unexpected HTTP {resp.status_code} fetching {url}")
    return resp.text


def _get_sitemap_xml(url: str) -> str:
    """A sitemap URL returns gzip bytes (no content-encoding header)."""
    resp = _get_resp(url, _HEADERS, timeout=90.0)
    if resp.status_code != 200:
        raise WatsonsError(f"unexpected HTTP {resp.status_code} fetching {url}")
    raw = resp.content
    if raw[:2] == b"\x1f\x8b":
        try:
            raw = gzip.decompress(raw)
        except (ValueError, EOFError) as e:
            raise WatsonsError(f"cannot decompress sitemap {url}: {e}") from e
    return raw.decode("utf-8", errors="replace")


def _norm_code(code: str) -> str:
    """Product code from a bare code, a /p/<code> URL or a full URL."""
    value = (code or "").strip()
    if not value:
        raise WatsonsError("product code must not be empty")
    if "/p/" in value:
        value = value.rsplit("/p/", 1)[-1].strip("/").split("?")[0]
    if not value.startswith("BP_"):
        raise WatsonsError(
            "product must be a Watsons product code like 'BP_1491427' "
            "(find one with watsons_search_products first)"
        )
    return value


def product_detail(code: str) -> dict:
    """Full detail of one product (OCC fields=FULL)."""
    pid = _norm_code(code)
    body = _get_json(f"{OCC_BASE}/products/{quote(pid)}?fields=FULL")
    if not isinstance(body, dict):
        raise WatsonsError(f"unexpected product response for {pid}")
    if "errors" in body:
        raise WatsonsError(f"Watsons API error for {pid}: {body['errors']}")
    return body


def product_reviews(code: str, page_size: int = 10) -> dict:
    """Reviews of one product (OCC). Returns {"reviews": [...]}."""
    pid = _norm_code(code)
    body = _get_json(
        f"{OCC_BASE}/products/{quote(pid)}/reviews?fields=DEFAULT&pageSize={page_size}"
    )
    if not isinstance(body, dict):
        raise WatsonsError(f"unexpected reviews response for {pid}")
    return body


def stores_page(page_size: int = 100, page: int = 0) -> dict:
    """One page of the OCC /stores endpoint (raw body)."""
    body = _get_json(
        f"{OCC_BASE}/stores?fields=DEFAULT&pageSize={page_size}&currentPage={page}"
    )
    if not isinstance(body, dict):
        raise WatsonsError("unexpected stores response")
    return body


def stores(page_size: int = 100) -> dict:
    """All stores (541), paged through the OCC /stores endpoint."""
    all_stores: list = []
    page = 0
    total = None
    while True:
        body = stores_page(page_size, page)
        batch = body.get("stores") or []
        all_stores.extend(batch)
        pg = body.get("pagination") or {}
        total = pg.get("totalResults", len(all_stores))
        if not batch or len(all_stores) >= (total or 0):
            break
        page += 1
        if page > 20:  # safety valve — 541 stores fit in 6 pages of 100
            break
    return {"stores": all_stores, "total": total or len(all_stores)}


def category_detail(category_id: str) -> dict:
    """One category's OCC detail (name, image, subcategories)."""
    cid = str(category_id).strip().strip("/")
    if not cid:
        raise WatsonsError("category id must not be empty")
    body = _get_json(
        f"{OCC_BASE}/catalogs/wtctrProductCatalog/Online/categories/{quote(cid)}?fields=FULL"
    )
    if not isinstance(body, dict):
        raise WatsonsError(f"unexpected category response for {cid}")
    if "errors" in body:
        raise WatsonsError(f"Watsons API error for category {cid}: {body['errors']}")
    return body


def fetch_product_sitemap() -> str:
    """The official product sitemap XML (8,325 product URLs)."""
    return _get_sitemap_xml(SITEMAP_PRODUCT)


def fetch_category_sitemap() -> str:
    """The official category sitemap XML (834 categories + 497 brands)."""
    return _get_sitemap_xml(SITEMAP_CATEGORY)


def fetch_listing_html(path: str) -> str:
    """A server-rendered listing page: category (/x/c/<id>) or brand
    (/x/b/<id>). path may be a full watsons.com.tr URL or a site path.
    Returns the raw HTML (first page only — the SSR ignores ?page=
    and ?sort=; see the module docstring)."""
    value = (path or "").strip()
    if not value:
        raise WatsonsError("listing path must not be empty")
    if value.startswith("http"):
        if "watsons.com.tr" not in value:
            raise WatsonsError("listing must be a watsons.com.tr URL or path")
        value = value.split("watsons.com.tr", 1)[-1]
    if not value.startswith("/"):
        value = "/" + value
    if "/c/" not in value and "/b/" not in value:
        raise WatsonsError(
            "listing must be a category (/…/c/<id>) or brand (/…/b/<id>) path "
            "(find one with watsons_list_categories / watsons_list_brands first)"
        )
    return _get_html(f"{SITE_BASE}{value}")


def fetch_home_html() -> str:
    """Homepage HTML (brand directory source + health probe)."""
    return _get_html(SITE_BASE + "/")


def health_check() -> dict:
    """Two polite probes: the OCC stores endpoint + the homepage.

    Returns {"status": "ok"|"blocked"|"error", "http_status": int|None,
    "url": ..., "detail": ...}. Used by the `watsons_health` tool.
    """
    url = OCC_BASE + "/stores"
    try:
        stores_page(page_size=1, page=0)
        fetch_home_html()
    except WatsonsError as e:
        msg = str(e)
        if "403" in msg:
            return {"status": "blocked", "http_status": 403, "url": url, "detail": msg}
        if "429" in msg:
            return {"status": "blocked", "http_status": 429, "url": url, "detail": msg}
        return {"status": "error", "http_status": None, "url": url, "detail": msg}
    return {"status": "ok", "http_status": 200, "url": url}
