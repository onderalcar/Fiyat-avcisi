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

## WhatsApp bildirimleri

Fiyat Avcısı, bir taramada yeni indirim bulunduğunda Meta WhatsApp Cloud API üzerinden
tek bir özet gönderir. Kişisel WhatsApp numarası alıcı olarak kullanılabilir.
Gönderici için bir WhatsApp Business Platform numarası, mesaj gönderme yetkili bir
erişim anahtarı ve Meta tarafından onaylanmış Türkçe şablon gerekir.
Alıcı, bu tür mesajları almayı kabul etmiş olmalıdır.

WhatsApp Manager'da `telefon_indirim_bildirimi` adlı, Türkçe (`tr`), konumsal
parametreli bir pazarlama şablonu oluşturun. Gövde metni:

```
Fiyat Avcısı {{1}} yeni telefon indirimi buldu. En yüksek düşüş: {{2}}. Güncel fiyat: {{3}}. Diğer fırsatlar: https://github.com/onderalcar/Fiyat-avcisi/issues
```

Şablon onaylandıktan sonra GitHub deposunun **Settings → Secrets and variables → Actions**
bölümüne `WHATSAPP_CLOUD_CONFIG` adlı bir _repository secret_ ekleyin. İçeriği tek bir JSON nesnesi
olmalıdır. Değerler aşağıdaki örnekte yer tutucudur, depoya veya bir konuya yazılmamalıdır.

```json
{"access_token":"META_ERISIM_ANAHTARI","phone_number_id":"META_GONDERICI_NUMARA_KIMLIGI","recipient":"905XXXXXXXXX"}
```

Alıcı numarasını ülke koduyla ve yalnız rakamlarla girin. Meta test numarası
kullanılıyorsa alıcıyı API Setup ekranından ekleyip doğrulayın. GitHub Actions'ta
**Run workflow** menüsünde `whatsapp_test` seçilerek tarama başlatmadan bir deneme
mesajı gönderilebilir. Meta isteğinin kabul edilmesi ile mesajın telefona ulaşması
ayrı aşamalardır.
