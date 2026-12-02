"""Parsers for watsons_mcp — pure functions over recorded/live payloads.

Sources:
- OCC JSON (api.watsons.com.tr): product detail (fields=FULL),
  reviews, stores, category detail.
- Official sitemaps (www.watsons.com.tr/api/v2/wtctr/sitemaps/):
  Product (8,325 product URLs) and Category (834 categories +
  497 brands).
- Server-rendered listing HTML (category /…/c/<id> and brand
  /…/b/<id> pages): 28 product cards per page with prices. The SSR
  ignores ?page= and ?sort=, so listings are page-1 only.
"""
from __future__ import annotations

import html as _html
import re
from urllib.parse import unquote

PAGE_SIZE = 28  # cards rendered per listing page

_TR_FOLD = str.maketrans({
    "İ": "i", "I": "i", "ı": "i", "Ş": "s", "ş": "s", "Ğ": "g", "ğ": "g",
    "Ü": "u", "ü": "u", "Ö": "o", "ö": "o", "Ç": "c", "ç": "c",
})


def tr_fold(text: str) -> str:
    """Turkish-insensitive fold for matching (ş→s, ğ→g, ı/i→i, …)."""
    return (text or "").translate(_TR_FOLD).lower()


def parse_price_try(text: str) -> float | None:
    """Parse a Turkish price like "3.499,90" → 3499.90."""
    if text is None:
        return None
    cleaned = str(text).strip().replace(".", "").replace(",", ".")
    try:
        return float(cleaned)
    except ValueError:
        return None


def _clean_text(text: str | None) -> str:
    if not text:
        return ""
    text = re.sub(r"<!--.*?-->", " ", text, flags=re.S)
    text = re.sub(r"<[^>]+>", " ", text)
    text = _html.unescape(text)
    return re.sub(r"\s+", " ", text).strip()


def _slug_name(slug: str) -> str:
    """Turn a URL slug into a readable name: 'loreal-paris-telescopic-maskara-gold-black' → 'Loreal Paris Telescopic Maskara Gold Black'."""
    slug = unquote(slug or "").strip("/").split("/")[-1]
    slug = re.sub(r"-\d+$", "", slug)  # trailing variant numbers
    return " ".join(w.capitalize() for w in slug.split("-") if w)


# ---------------------------------------------------------------- sitemaps

def parse_product_sitemap(xml: str, query: str, limit: int = 10) -> dict:
    """Keyword search over the official product sitemap.

    The site's own search index is down (Solr collection missing —
    verified live 2026-12-02, the /arama page renders zero cards),
    so search matches the query against product URL slugs
    (Turkish-insensitive, all words must match). Returns each match's
    slug-derived name, BP code and URL — prices come from
    watsons_get_product. A nonsense query returns zero matches.
    """
    query = (query or "").strip()
    words = [tr_fold(w) for w in query.split() if w]
    if not words:
        raise ValueError("query must not be empty")
    urls = re.findall(r"<loc>\s*(https://www\.watsons\.com\.tr/[^<\s]+/p/(BP_[^<\s/]+))\s*</loc>", xml)
    matches = []
    for url, code in urls:
        slug = url.split("/p/")[0].rsplit("/", 1)[-1]
        folded = tr_fold(unquote(slug))
        if all(w in folded for w in words):
            matches.append({
                "name": _slug_name(slug),
                "code": code,
                "url": url,
            })
    return {
        "query": query,
        "total_matches": len(matches),
        "products": matches[: max(1, min(limit, 50))],
        "count": min(len(matches), max(1, min(limit, 50))),
        "note": (
            "Search matches product names in the official product sitemap "
            "(8,325 products); the site's own search index is currently down, "
            "so prices are not listed here — use watsons_get_product for a price."
        ),
    }


def parse_category_sitemap(xml: str, top: str | None = None) -> dict:
    """The full category directory from the official category sitemap
    (834 categories — the sitemap also carries 497 brand URLs, which
    parse_brands reads). Each entry: full path, Turkish name (from the
    last slug), category code(s) and URL. top: optional first path
    segment to filter by, e.g. "makyaj", "cilt-bakim"."""
    urls = re.findall(r"<loc>\s*(https://www\.watsons\.com\.tr/[^<\s]+/c/([^<\s]+))\s*</loc>", xml)
    cats = []
    seen: set[str] = set()
    for url, code in urls:
        if url in seen:
            continue
        seen.add(url)
        path = url.split("watsons.com.tr/", 1)[-1].rsplit("/c/", 1)[0]
        segments = [s for s in path.split("/") if s]
        if top and segments and tr_fold(segments[0]) != tr_fold(top):
            continue
        cats.append({
            "name": _slug_name(segments[-1]) if segments else path,
            "path": "/" + path,
            "code": code,
            "url": url,
            "depth": len(segments),
            "top_level": segments[0] if segments else "",
        })
    tops = sorted({c["top_level"] for c in cats if c["top_level"]})
    return {"total": len(cats), "count": len(cats), "top_levels": tops, "categories": cats}


# ---------------------------------------------------------------- listings

_CARD_LINK_RE = re.compile(
    r'<a[^>]*class="product-list-item__link"[^>]*href="([^"]+/p/(BP_[^"]+))"[^>]*>',
    re.S,
)
_NAME_RE = re.compile(
    r'<h3 class="product-list-item__name">\s*(.*?)\s*(?:<!---->)?</h3>', re.S
)
_PRICE_RE = re.compile(
    r'<div class="product-list-item__price[^>]*>\s*([\d.,]+)\s*₺\s*</div>'
)
_RATING_RE = re.compile(
    r'class="product-list-item__rating"[^>]*aria-label="5 yıldız üzerinden ([\d,]+), (\d+) değerlendirme"'
)
_TOTAL_RE = re.compile(
    r'class="total-found__label">\s*([\d.]+)\s*Ürün'
)
_IMG_RE = re.compile(r'<img[^>]*alt="([^"]*)"[^>]*src="(https://media\.watsons\.com\.tr/[^"]+)"')


def parse_listing_html(html_text: str) -> dict:
    """Parse a server-rendered category/brand listing page.

    Returns the category total (from the "N Ürün" label) and the
    28 first-page products in display order, each with name, BP code,
    URL, shelf price in TRY and rating/review count when present.
    Only the first page is ever rendered (the SSR ignores ?page=
    and ?sort=), so there is no page argument.
    """
    total_m = _TOTAL_RE.search(html_text)
    total = int(total_m.group(1).replace(".", "")) if total_m else None
    anchors = list(_CARD_LINK_RE.finditer(html_text))
    products = []
    for i, anchor in enumerate(anchors):
        region_end = anchors[i + 1].start() if i + 1 < len(anchors) else len(html_text)
        region = html_text[anchor.start():region_end]
        href, code = anchor.group(1), anchor.group(2)
        name_m = _NAME_RE.search(region)
        price_m = _PRICE_RE.search(region)
        rating_m = _RATING_RE.search(region)
        img_m = _IMG_RE.search(region)
        name = _clean_text(name_m.group(1)) if name_m else _slug_name(href)
        price = parse_price_try(price_m.group(1)) if price_m else None
        products.append({
            "name": name,
            "code": code,
            "url": "https://www.watsons.com.tr" + href if href.startswith("/") else href,
            "price_try": price,
            "price_formatted": (price_m.group(1) + " ₺") if price_m else None,
            "image_url": img_m.group(2) if img_m else None,
            "rating": float(rating_m.group(1).replace(",", ".")) if rating_m else None,
            "review_count": int(rating_m.group(2)) if rating_m else None,
        })
    return {"total": total, "count": len(products), "products": products}


# ---------------------------------------------------------------- OCC JSON

def parse_product_detail(body: dict) -> dict:
    """Compact view of an OCC fields=FULL product."""
    price = body.get("price") or {}
    stock = body.get("stock") or {}
    images = body.get("images") or []
    brand = None
    if images and isinstance(images[0], dict):
        ext = images[0].get("extendedAltText") or {}
        brand = ext.get("masterBrandCategoryName")
    cats = [
        {"code": c.get("code"), "name": c.get("name")}
        for c in (body.get("categories") or []) if isinstance(c, dict)
    ]
    variants = []
    for v in (body.get("variantOptions") or [])[:6]:
        if not isinstance(v, dict):
            continue
        pd = v.get("priceData") or {}
        st = v.get("stock") or {}
        variants.append({
            "code": v.get("code"),
            "price_try": pd.get("value"),
            "stock_status": (st.get("stockLevelStatus")),
        })
    return {
        "code": body.get("code"),
        "name": body.get("name") or body.get("baseProductName"),
        "url": "https://www.watsons.com.tr" + (body.get("url") or ""),
        "brand": brand,
        "price_try": price.get("value"),
        "price_formatted": price.get("formattedValue"),
        "stock_level": stock.get("stockLevel"),
        "stock_status": stock.get("stockLevelStatus"),
        "in_stock": stock.get("stockLevelStatus") == "inStock",
        "purchasable": body.get("purchasable"),
        "average_rating": body.get("averageRating"),
        "number_of_reviews": body.get("numberOfReviews"),
        "ean": body.get("ean"),
        "categories": cats,
        "description": _clean_text(body.get("description"))[:2000],
        "images": [
            (im.get("url") if isinstance(im, dict) else None)
            for im in images[:5]
        ],
        "variants": variants,
        "promotions": [
            (p.get("description") if isinstance(p, dict) else p)
            for p in (body.get("promotions") or [])
        ][:5],
    }


def parse_reviews(body: dict, code: str) -> dict:
    """Review list of one product (OCC /products/<code>/reviews)."""
    reviews = body.get("reviews") or []
    parsed = []
    ratings = []
    for r in reviews:
        if not isinstance(r, dict):
            continue
        rating = r.get("rating")
        if isinstance(rating, (int, float)):
            ratings.append(float(rating))
        parsed.append({
            "alias": (r.get("alias") or "").strip(),
            "rating": rating,
            "headline": (r.get("headline") or "").strip(),
            "comment": (r.get("comment") or "").strip(),
            "date": r.get("date"),
        })
    avg = round(sum(ratings) / len(ratings), 2) if ratings else None
    return {
        "code": code,
        "total": len(parsed),
        "average_rating": avg,
        "reviews": parsed,
    }


def parse_stores(body: dict, city: str | None = None, limit: int = 20) -> dict:
    """Store list (OCC /stores, 541 stores). city: optional
    Turkish-insensitive substring match on town/district/address."""
    stores = body.get("stores") or []
    total = body.get("total")
    if total is None:
        total = (body.get("pagination") or {}).get("totalResults", len(stores))
    cities = sorted({(s.get("address") or {}).get("town") for s in stores if (s.get("address") or {}).get("town")})
    wanted = tr_fold(city) if city else None
    out = []
    for s in stores:
        addr = s.get("address") or {}
        geo = s.get("geoPoint") or {}
        town = addr.get("town") or ""
        if wanted and wanted not in tr_fold(f"{town} {addr.get('district') or ''} {addr.get('line1') or ''}"):
            continue
        hours = []
        oh = s.get("openingHours") or {}
        for day in oh.get("weekDayOpeningList") or []:
            ot, ct = day.get("openingTime") or {}, day.get("closingTime") or {}
            hours.append({
                "day": day.get("weekDay"),
                "open": ot.get("formattedHour"),
                "close": ct.get("formattedHour"),
                "closed": bool(day.get("closed")),
            })
        out.append({
            "name": s.get("displayName") or s.get("name"),
            "code": s.get("code"),
            "city": town,
            "district": addr.get("district"),
            "address": addr.get("formattedAddress") or addr.get("line1"),
            "phone": addr.get("formattedPhone") or addr.get("phone"),
            "latitude": geo.get("latitude"),
            "longitude": geo.get("longitude"),
            "opening_hours": hours,
        })
    return {
        "total": total,
        "cities": cities,
        "count": min(len(out), max(1, min(limit, 50))),
        "stores": out[: max(1, min(limit, 50))],
    }


def parse_brands(xml: str, query: str | None = None) -> dict:
    """Brand directory from the official category sitemap, which mixes
    category (/c/) and brand (/b/) URLs: 497 brands on the live
    sitemap (the homepage only lists 111)."""
    links = re.findall(
        r"<loc>\s*(https://www\.watsons\.com\.tr/[^<\s]+/b/(\d+))\s*</loc>", xml
    )
    seen: dict[str, dict] = {}
    for url, code in links:
        slug = url.split("watsons.com.tr/", 1)[-1].rsplit("/b/", 1)[0].strip("/")
        seen[code] = {
            "name": _slug_name(slug),
            "slug": slug,
            "code": code,
            "url": url,
        }
    brands = sorted(seen.values(), key=lambda b: tr_fold(b["name"]))
    if query:
        wanted = tr_fold(query)
        brands = [b for b in brands if wanted in tr_fold(b["name"])]
    return {"total": len(brands), "count": len(brands), "brands": brands}


def parse_category_detail(body: dict) -> dict:
    """Compact view of an OCC category."""
    subs = [
        {"code": s.get("code"), "name": s.get("name")}
        for s in (body.get("subcategories") or []) if isinstance(s, dict)
    ]
    return {
        "code": body.get("id"),
        "name": body.get("name"),
        "url": body.get("url"),
        "image": (body.get("image") or {}).get("url") if isinstance(body.get("image"), dict) else None,
        "subcategories": subs,
    }
