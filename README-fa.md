# watsons-mcp 🇹🇷

[![mohammad-abbasi-sh/watsons-mcp MCP server](https://glama.ai/mcp/servers/mohammad-abbasi-sh/watsons-mcp/badges/score.svg)](https://glama.ai/mcp/servers/mohammad-abbasi-sh/watsons-mcp)

mcp-name: io.github.mohammad-abbasi-sh/watsons-mcp

سرور MCP غیررسمی و **فقط‌خواندنی** برای **واتسونز ترکیه** (watsons.com.tr) — دومین زنجیرهٔ بزرگ بهداشت و زیبایی / مراقبت شخصی ترکیه (۵۰۰ فروشگاه در ۷۱ شهر، فروشگاه پانصدم ژوئیهٔ ۲۰۲۶ افتتاح شد، گروه AS Watson): جست‌وجوی محصول، جزئیات کامل محصول، نظرات، فهرست دسته‌ها و برندها، فهرست دسته‌بندی، فهرست برندها، آمار قیمت و مکان‌یاب فروشگاه‌ها.

> بخشی از «کارخانهٔ MCP ترکیه» (خط تولید به سبک سپهر). وابسته به واتسونز نیست.

## برای ایجنت‌های هوش مصنوعی

به پیکربندی MCP client خود اضافه کنید (stdio):

```json
{
  "mcpServers": {
    "watsons": {
      "command": "uvx",
      "args": ["watsons-mcp==0.1.0"]
    }
  }
}
```

یا به‌صورت محلی اجرا کنید: `python -m watsons_mcp.server` (نیازمند `mcp<2` و `curl-cffi`).

## ابزارها

| ابزار | توضیح |
|------|--------|
| `watsons_search_products` | جست‌وجوی محصول با کلیدواژهٔ ترکی (تطابق با نقشهٔ سایت، ۸٬۳۲۵ محصول) |
| `watsons_get_product` | جزئیات کامل یک محصول — `product`: کد BP (مثل `BP_1491427`) یا نشانی کامل |
| `watsons_product_reviews` | نظرات یک محصول — امتیاز، تیتر، متن، نام مستعار، تاریخ |
| `watsons_category_products` | محصولات یک دسته — `category`: مسیری مثل `/makyaj/c/100` |
| `watsons_list_categories` | فهرست کامل دسته‌ها (۸۳۴ دسته)، با فیلتر اختیاری `top` |
| `watsons_list_brands` | فهرست برندها (۴۹۷ برند)، با فیلتر اختیاری `query` |
| `watsons_brand_products` | محصولات یک برند — `brand`: مسیری مثل `/flormar/b/3193` |
| `watsons_list_stores` | فروشگاه‌های واتسونز (۵۴۱ فروشگاه)، با فیلتر اختیاری `city` |
| `watsons_price_stats` | آمار قیمت یک دسته (کمینه/میانه/میانگین/بیشینه، لیر) |
| `watsons_health` | بررسی در دسترس بودن واتسونز در حال حاضر |

خروجی نمونه (`watsons_get_product` / BP_1491427):

```json
{"code": "BP_1491427", "name": "Anua Heartleaf %77 Soothing Tonik 250 ml",
 "brand": "ANUA", "price_try": 1199.9, "price_formatted": "1.199,90 ₺",
 "stock_level": 1259, "stock_status": "inStock", "in_stock": true,
 "average_rating": 0.0, "number_of_reviews": 0}
```

نکته‌ها:
- داده‌ها از API عمومی OCC خود فروشگاه (`api.watsons.com.tr`، بدون کلید و بدون ورود) و نقشه‌های رسمی سایت و صفحات فهرستِ رندرشده در سرور می‌آیند.
- دو محدودیت صادقانه، هر دو در ۲۰۲۶-۱۲-۰۲ به‌صورت زنده بررسی شده‌اند: فهرست جست‌وجوی خود سایت از کار افتاده است — مجموعهٔ محصول Solr آن گم شده (`Collection not found: master_wtctr_Product_flip`) و صفحهٔ زندهٔ `/arama` صفر محصول نشان می‌دهد. بنابراین جست‌وجو کلیدواژه‌ها را با نقشهٔ رسمی محصول (۸٬۳۲۵ محصول) تطبیق می‌دهد و نام/کد/نشانی را بدون قیمت برمی‌گرداند؛ برای قیمت از `watsons_get_product` استفاده کنید.
- فهرست‌های دسته/برند فقط صفحهٔ اول را نشان می‌دهند (۲۸ محصول): صفحهٔ رندرشده در سرور پارامترهای `?page=` و `?sort=` را نادیده می‌گیرد — `page=1` و `page=2` کارت‌های یکسانی برمی‌گردانند.
- فروشگاه پشت Akamai است: کرل ساده HTTP 403 می‌گیرد، پس لایهٔ انتقال با چرخش اثر انگشت و تلاش مجدد از جعل TLS کروم استفاده می‌کند. درخواست‌ها با فاصلهٔ حدود ۱٫۵ ثانیه فرستاده می‌شوند.
- قیمت‌ها قیمت‌های زندهٔ قفسه به لیر هستند و با کمپین‌ها تغییر می‌کنند — پیش از خرید در سایت رسمی بررسی کنید.

## توسعه

```bash
python3 -m venv .venv && .venv/bin/pip install "mcp<2" "curl-cffi>=0.7,<1.0" pytest
.venv/bin/python -m pytest tests/test_parse.py -q   # آفلاین، با فیکسچرهای ضبط‌شده
.venv/bin/python -m pytest tests/test_live.py -q    # زنده، در برابر watsons.com.tr
.venv/bin/python tests/smoke_live.py                # تست دود روزانه
```

## مجوز

[PolyForm Noncommercial 1.0.0](https://polyformproject.org/licenses/noncommercial/1.0.0/) — برای استفادهٔ شخصی و غیرتجاری رایگان است؛ استفادهٔ تجاری به مجوز جداگانه نیاز دارد.

Built by [Mohammad Abbasi](https://github.com/mohammad-abbasi-sh) — [Almanibama](https://almanibama.ir) · [mabbasi.ir](https://mabbasi.ir)
