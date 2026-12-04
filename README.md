# Fiyat Avcısı

Samsung, Xiaomi, POCO, HONOR ve vivo'nun resmî Türkiye mağazalarındaki telefon fiyatlarını izler. POCO fiyatları Xiaomi Türkiye mağazasından alınır.

## Nasıl çalışır?

- GitHub Actions her saatin 7. ve 37. dakikasında tarama planlar. Akış elle de çalıştırılabilir.
- Tarayıcı yalnızca yapılandırılmış, stokta ve TRY cinsinden yayımlanan satış fiyatlarını okur. Mağazada SKU varsa karşılaştırma SKU üzerinden yapılır. Veri alınamayan teklifler son geçmiş fiyatlarıyla gösterilir ve güncel sayılmaz.
- İlk gözlem fiyat geçmişini başlatır. Daha sonraki fiyatlar aynı teklifin önceki 30 günde gözlenen en yüksek fiyatıyla karşılaştırılır. %10, %20, %30 veya %40 eşiği ilk kez aşıldığında yeni düşüş raporlanır. Kupon, takas ve taksit tutarları tarama kapsamının dışındadır.
- GitHub Actions güncel veriyi ve son tarama raporunu depoya kaydeder. Yeni eşik aşımlarını bir GitHub konusu olarak açar. GitHub'ın kişisel bildirimleri takip ayarlarına bağlıdır.

## Yerel çalıştırma

Python 3.11 veya üzeri yeterlidir.

```sh
python3 takip.py
python3 -m http.server 3000 --directory panel
```

Panel taranan teklifleri, fiyat geçmişini ve mağaza durumunu gösterir. Tarama hedefleri `hedef_url_ler.json` dosyasındadır. Panelin verisi `panel/veri.json` dosyasında, son taramanın indirim özeti `firsat_raporu.md` dosyasındadır.
