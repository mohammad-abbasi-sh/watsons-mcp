"""Daily smoke probe (CI): search + one product + categories + stores + health.

Run with:  python tests/smoke_live.py
Exit 0 = site reachable, exit 1 = blocked/error (visible in CI).
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from watsons_mcp.server import (  # noqa: E402
    watsons_category_products,
    watsons_get_product,
    watsons_health,
    watsons_list_categories,
    watsons_list_stores,
    watsons_search_products,
)


def main() -> int:
    try:
        res = json.loads(watsons_search_products("şampuan", limit=5))
        assert "error" not in res, res.get("error")
        assert res["total_matches"] > 100
        assert res["count"] == 5
        pr = json.loads(watsons_get_product(res["products"][0]["code"]))
        assert "error" not in pr, pr.get("error")
        assert pr["price_try"] > 0
        assert pr["brand"]
        cats = json.loads(watsons_list_categories())
        assert "error" not in cats, cats.get("error")
        assert cats["total"] > 800
        cat = json.loads(watsons_category_products("/makyaj/c/100", limit=3))
        assert "error" not in cat, cat.get("error")
        assert cat["count"] == 3
        stores = json.loads(watsons_list_stores(city="İstanbul", limit=3))
        assert "error" not in stores, stores.get("error")
        assert stores["count"] == 3
        assert stores["total"] > 10
        health = json.loads(watsons_health())
        assert health["status"] == "ok", health
        print(
            f"SMOKE OK: search şampuan total_matches={res['total_matches']} | "
            f"product {pr['name'][:40]} {pr['price_try']} TL | "
            f"categories={cats['total']} | İstanbul stores={stores['total']} | "
            f"health ok"
        )
        return 0
    except Exception as e:  # noqa: BLE001 — smoke probe reports and exits 1
        print(f"SMOKE FAIL: {e}")
        return 1


if __name__ == "__main__":
    sys.exit(main())
