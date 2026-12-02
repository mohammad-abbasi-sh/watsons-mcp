# watsons-mcp 🇹🇷

[![mohammad-abbasi-sh/watsons-mcp MCP server](https://glama.ai/mcp/servers/mohammad-abbasi-sh/watsons-mcp/badges/score.svg)](https://glama.ai/mcp/servers/mohammad-abbasi-sh/watsons-mcp)

mcp-name: io.github.mohammad-abbasi-sh/watsons-mcp

**Watsons Türkiye** (watsons.com.tr) için resmi olmayan, **salt okunur** MCP sunucusu — Türkiye'nin 2 numaralı sağlık & güzellik / kişisel bakım perakende zinciri (71 ilde 500 mağaza, 500. mağaza Temmuz 2026'da açıldı, AS Watson Group): ürün arama, tam ürün detayı, yorumlar, kategori ve marka listeleri, kategori dizini, marka dizini, fiyat istatistikleri ve mağaza bulucu.

> "Turkey MCP factory" (Sepehr tarzı hat) projesinin bir parçasıdır. Watsons ile bağlantısı yoktur.

## Yapay zekâ ajanları için

MCP istemci yapılandırmanıza ekleyin (stdio):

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

Veya yerelde çalıştırın: `python -m watsons_mcp.server` (`mcp<2`, `curl-cffi` gerekir).

## Araçlar

| Araç | Açıklama |
|------|----------|
| `watsons_search_products` | Türkçe anahtar kelimeyle ürün arama (site haritası eşleşmesi, 8.325 ürün) |
| `watsons_get_product` | Bir ürünün tam detayı — `product`: BP kodu (ör. `BP_1491427`) veya tam URL |
| `watsons_product_reviews` | Bir ürünün yorumları — puan, başlık, yorum, rumuz, tarih |
| `watsons_category_products` | Bir kategorinin ürünleri — `category`: `/makyaj/c/100` gibi yol |
| `watsons_list_categories` | Tam kategori dizini (834 kategori), isteğe bağlı `top` filtresi |
| `watsons_list_brands` | Marka dizini (497 marka), isteğe bağlı `query` filtresi |
| `watsons_brand_products` | Bir markanın ürünleri — `brand`: `/flormar/b/3193` gibi yol |
| `watsons_list_stores` | Watsons mağazaları (541), isteğe bağlı `city` filtresi |
| `watsons_price_stats` | Bir kategori için fiyat istatistikleri (min/medyan/ortalama/maks, TL) |
| `watsons_health` | Watsons'a şu anda erişilebilir mi kontrolü |

Örnek çıktı (`watsons_get_product` / BP_1491427):

```json
{"code": "BP_1491427", "name": "Anua Heartleaf %77 Soothing Tonik 250 ml",
 "brand": "ANUA", "price_try": 1199.9, "price_formatted": "1.199,90 ₺",
 "stock_level": 1259, "stock_status": "inStock", "in_stock": true,
 "average_rating": 0.0, "number_of_reviews": 0}
```

Notlar:
- Veriler, mağazanın kendi herkese açık OCC API'sinden (`api.watsons.com.tr`, anahtar yok, giriş yok) ve resmi site haritaları ile sunucuda oluşturulan listeleme sayfalarından gelir.
- İki dürüst sınır, ikisi de 2026-12-02'de canlı doğrulandı: sitenin kendi arama dizini çalışmıyor — Solr ürün koleksiyonu eksik (`Collection not found: master_wtctr_Product_flip`), bu yüzden canlı `/arama` sayfası sıfır ürün gösteriyor. Arama bu nedenle anahtar kelimeleri resmi ürün site haritasıyla (8.325 ürün) eşleştirir ve fiyat içermeden ad/kod/URL döndürür; fiyat için `watsons_get_product` kullanın.
- Kategori/marka listeleri yalnızca ilk sayfayı gösterir (28 ürün): sunucuda oluşturulan sayfa `?page=` ve `?sort=` parametrelerini yok sayar — `page=1` ve `page=2` aynı kartları döndürür.
- Mağaza Akamai arkasındadır: düz curl HTTP 403 alır, bu yüzden aktarım parmak izi dönüşümü + yeniden denemelerle Chrome TLS taklidi kullanır. İstekler ~1,5 sn arayla gönderilir.
- Fiyatlar canlı TL raf fiyatlarıdır ve kampanyalarla değişir — satın almadan önce resmi siteden doğrulayın.

## Geliştirme

```bash
python3 -m venv .venv && .venv/bin/pip install "mcp<2" "curl-cffi>=0.7,<1.0" pytest
.venv/bin/python -m pytest tests/test_parse.py -q   # çevrimdışı, kayıtlı örnekler
.venv/bin/python -m pytest tests/test_live.py -q    # canlı, watsons.com.tr'ye karşı
.venv/bin/python tests/smoke_live.py                # günlük duman testi
```

## Lisans

[PolyForm Noncommercial 1.0.0](https://polyformproject.org/licenses/noncommercial/1.0.0/) — kişisel ve ticari olmayan kullanım için ücretsizdir; ticari kullanım için ayrı bir lisans gerekir.

Built by [Mohammad Abbasi](https://github.com/mohammad-abbasi-sh) — [Almanibama](https://almanibama.ir) · [mabbasi.ir](https://mabbasi.ir)
