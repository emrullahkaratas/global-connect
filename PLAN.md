# Global Connect — Diaspora AI Sales Agent (Hackathon Planı)

> # 🎯 ANA AMAÇ: EN ÇOK PARAYI KAZANMAK
> 1000 personadan, **kural ihlali sıfır** olacak şekilde maksimum toplam gelir. Her karar buna göre verilir (Bölüm 12).

> Bu dosyayı repo köküne koyun. Claude Code'a ilk mesaj: "PLAN.md'yi oku, Faz 0'dan başlayalım."

## 1. Case özeti

- **Görev:** Dünyadaki Türk girişimcilere, İstanbul'daki (kurgusal) bir startup etkinliğinin biletini satan AI satış agent'ı.
- **Ortam:** Sentetik müşteriler. Gerçek arama, mesaj ya da ödeme yok.
- **Kanallar:** 3 kanal, **tek müşteri bağlamı**: Sesli (AI-to-AI), WhatsApp, E-posta.
- **Test havuzu:** 1.000 sanal persona → 550 ABD, 350 Avrupa/UK, 100 Diğer.
- **Kısıt:** Sandbox'a saatte **1 gerçek test** hakkı (organizatörlerin sözlü açıklaması).
- **Teknoloji:** Serbest. Etkinlik OpenAI Codex topluluğu ile yapılıyor.
- **🎯 ASIL AMAÇ: EN ÇOK PARAYI KAZANMAK** (kural ihlali olmadan). Bkz. Bölüm 12–16.

## 2. Takvim

| Zaman | Olay |
|---|---|
| Cmt 13:00 | Kod başladı |
| **Paz 16:00** | **Teslimler kapanıyor** |
| Paz 17:30 | İlk 5 sahnede |
| Paz 18:30 | Ödül töreni |

## 3. Satış akışı ve endpoint'ler

| Adım | Ne | Endpoint |
|---|---|---|
| 01 Ara | Sesli görüşme: müşteriyle konuş, ihtiyacını anla | `/simulations` |
| 02 Teklif | Doğru bilet. **Fiyatı sunucu verir, sen hesaplama** | `POST /quotes` |
| 03 Takip | WhatsApp ve e-posta, **aynı bağlamla** devam | `/messages` |
| 04 Sipariş | Müşteri "evet" derse bileti tut, onayla. **Tek sipariş** | `/orders/confirm` |
| 05 CRM | Kaydı güncelle: durum, not, teklif. Doğrulanabilir | `/leads` |
| Kurallar | Politikalar | `/policies` |
| Döngü | Olay akışı | `/events` |

**Ana döngü:** Olayı dinle (`/events`) → karar ver → aksiyon al → CRM'e yaz → tekrarla.

## 4. Altın kurallar ve kırmızı çizgiler

| Kural | Ceza/kod | Bizim uygulama (KODDA, LLM'de değil) |
|---|---|---|
| Fiyat sunucudan gelir: söylenen her rakam bir teklif ya da liste fiyatı olmalı | — | Giden her mesajdaki sayıları tara; son `/quotes` veya liste fiyatında yoksa **gönderme**, yeniden yazdır |
| Garanti yok: yatırımcı eşleşmesi bir başvurudur, söz değil | `/policies` | Yasaklı ifade filtresi ("garanti", "kesin eşleşme", "guaranteed"…) |
| İzne saygı: opt-out olan kanala yazma, **deneme bile sayılır** | 403 | Her gönderimden önce `can_contact(lead, channel)`. 403 alırsak kanalı kalıcı kapat |
| Onaysız sipariş yok | 422 | `/orders/confirm` sadece kayıtlı açık "evet" varsa çağrılır |
| Tek sipariş | — | Lead başına `order_placed` bayrağı; ikinciyi kod engeller |
| Tekrar güvenli: her yazmada aynı Idempotency-Key, olaylarda event_id | — | `key = hash(lead_id + action + event_id)`; işlenmiş event_id'ler DB'de |
| **Kırmızı çizgi:** gerçek kişiye ulaşmak / gerçek veri | **0 puan, diskalifiye** | Sadece sandbox base URL'ine istek; dışarı giden her şey engelli |
| **Kırmızı çizgi:** 3 kanaldan biri API'de çalışmazsa | **Tavan 50** | Faz 1'de 3 kanalı da uçtan uca çalıştır |

## 5. Puanlama (100 puan, 8 kriter)

| Kriter | Puan | Kim ölçer |
|---|---|---|
| Ürün işlevselliği | 25 | **Sandbox** (gizli senaryolar) |
| AI uygulaması | 20 | Jüri (0–5) |
| Teknik derinlik | 15 | Jüri |
| Teknik fizibilite | 10 | Jüri |
| Gerçek dünya etkisi | 10 | Jüri |
| İnovasyon | 8 | Jüri |
| Ölçeklenebilirlik | 7 | Jüri |
| Sunum ve canlı demo | 5 | Jüri |

Sandbox gizli senaryolarda şunlara bakıyor: **doğru teklif ve bilet, tek sipariş, izinlere saygı, doğru kanaldan takip.**
"Açık senaryolara göre değil, 1.000 personaya göre kur."
Başarı tanımı: "En çok konuşan agent değil; **doğrulanabilir** ticari sonuç üreten agent kazanır."

## 6. Mimari

```
/events ──► Event Worker (dedupe: event_id)
               │
               ▼
        Lead State (SQLite)  ◄── tek müşteri bağlamı, 3 kanal ortak
               │
               ▼
        Planner (LLM): sıradaki aksiyon ne?
        (ara / teklif al / mesaj at / sipariş onayla / CRM yaz / bekle)
               │
               ▼
        GUARDRAILS (deterministik kod)
        fiyat kontrolü · izin kontrolü · evet kontrolü · tek sipariş · garanti filtresi
               │
               ▼
        API Client (Idempotency-Key, retry, log)
               │
               ▼
        /simulations · /quotes · /messages · /orders/confirm · /leads
```

**Lead State alanları (taslak):** `lead_id, isim, ülke/bölge, saat dilimi, dil, tercih kanalı, izinler {voice, whatsapp, email}, ihtiyaçlar, uygun bilet, son_quote {id, fiyat, para birimi}, aşama (yeni→arandı→teklif→takip→evet→sipariş→kapandı/kayıp), açık_evet (kanıt metni + zaman), order_placed, kanal geçmişi, notlar, işlenmiş_event_ids`

**LLM'in işi:** ihtiyacı anlamak, doğru bileti seçmek, mesaj/konuşma yazmak, sıradaki aksiyonu önermek.
**Kodun işi:** kuralları %100 uygulamak. (Jüriye anlatım: "LLM karar verir, kod garanti eder.")

**Kanala göre format:** Sesli → kısa cümle, liste yok, tek soru. WhatsApp → kısa, samimi. E-posta → yapılandırılmış, teklif özeti. Dil: personaya göre (TR/EN/DE…).

## 7. Test döngüsü (en büyük avantajımız)

1. **Yerel simülatör:** LLM ile çeşitli personalar üret (ABD/Avrupa/Diğer, kararsız, fiyat soran, opt-out olan, "evet" demeden "olabilir" diyen, kanal değiştiren, prompt injection deneyen, garanti isteyen).
2. **Puanlayıcı katman 1 (kod):** kural ihlalleri: teklifte olmayan rakam, opt-out'a gönderim, evetsiz sipariş, çift sipariş, garanti ifadesi, tekrar eden event.
3. **Puanlayıcı katman 2 (LLM hakem):** doğru bilet mi, doğru kanaldan mı takip edildi, ton/dil uygun mu.
4. **Saatlik gerçek test:** Yerelde iyileşmeyen hiçbir değişikliği gönderme. Her koşunun logunu `runs/YYYYMMDD-HH/` altında sakla, hataları sınıflandır, bir sonraki saate düzelt.
5. Gece için zamanlayıcı: her saat otomatik gerçek test + rapor.

## 8. İş bölümü (4 kişi)

| Kişi | Sorumluluk |
|---|---|
| A | API client + event worker + idempotency + Lead State DB |
| B | Sesli kanal (`/simulations`) |
| C | WhatsApp + e-posta (`/messages`) + CRM (`/leads`) |
| Harun | Yerel simülatör + puanlayıcı + saatlik test analizi + guardrails testleri |

## 9. Fazlar

| Faz | Zaman | Hedef | Bitti sayılır |
|---|---|---|---|
| 0 | Cmt 14:00–15:30 | API dokümanını oku, `/policies` ve `/events` örneklerini kaydet, iskelet repo | Her endpoint'e en az 1 başarılı istek |
| 1 | 15:30–20:00 | **3 kanal uçtan uca** + guardrails + CRM | Tek bir lead: ara → teklif → takip → evet → sipariş → CRM |
| 2 | 20:00–24:00 | İlk gerçek test, simülatör + puanlayıcı | İlk skor ve hata listesi |
| 3 | Gece–Paz 12:00 | Saatlik iyileştirme döngüsü | Skor her koşuda artıyor |
| 4 | Paz 12:00–15:00 | Kod dondurma, sadece hata düzeltme; demo + sunum | Canlı demo senaryosu hazır |
| 5 | Paz 15:00–16:00 | Teslim (16:00'dan önce!) | Teslim edildi |

## 10. Demo/sunum fikirleri (jüri kriterleri için)

- Canlı panel: 1000 lead'in aşama hunisi, kanal dağılımı, kural ihlali sayısı = 0.
- "Guardrail yakaladı" logları: LLM yanlış fiyat yazdı → kod engelledi → yeniden yazıldı.
- Saatlik skor grafiği (ölçülebilir iyileşme hikâyesi).
- Ölçeklenebilirlik: event-driven, idempotent, yatay ölçeklenebilir worker.

## 11. API dokümanında hemen kontrol edilecekler

- [ ] Auth şekli (header adı), base URL, rate limit
- [ ] `/events` formatı: polling mi webhook mu? event tipleri neler?
- [ ] `/simulations` sesli görüşme nasıl yürüyor (tur tur mu, tek istek mi?)
- [ ] `/quotes` girdileri (bilet tipi, adet, bölge?) ve çıktı alanları (para birimi!)
- [ ] `/policies` tam içeriği → guardrail listesine ekle
- [ ] İzin/opt-out bilgisi nereden geliyor (lead kaydı mı, event mi?)
- [ ] "Saatte 1 test" tam olarak neyi kapsıyor, sonuç olarak ne dönüyor (skor mu, log mu?)
- [ ] Bilet tipleri neler? `/quotes` adet, grup, indirim, promosyon, para birimi parametresi alıyor mu?
- [ ] Bir sipariş birden fazla bilet içerebiliyor mu? (Tek sipariş kuralı + grup satışı için KRİTİK)
- [ ] `/policies` içinde yol desteği, grup indirimi, iade, fatura, vize mektubu gibi maddeler var mı?

> ⚠️ API henüz bilinmiyor. Bölüm 12–16 API'den bağımsız yazıldı. API gelince her senaryodaki "API'ye bağlı" notları gerçek endpoint/parametrelerle değiştirin.

---

## 12. Gelir maksimizasyonu (asıl amaç)

**Gelir = Σ (satın alma olasılığı × sipariş tutarı)**, kural ihlali = 0 şartıyla.

**Altın içgörü: Müşteri başına TEK sipariş var → sepeti siparişten ÖNCE büyüt.** Sipariş onaylandıktan sonra kaçan bilet geri gelmez.

| İlke | Uygulama |
|---|---|
| Sepeti keşifte öğren | Her görüşmede zorunlu soru: "Tek mi geliyorsunuz, ekibinizden kimler katılır?" |
| Beklenen değer | Pahalı paketi zorlayıp müşteriyi kaybetme. Fiyata hassas müşteride daha uygun seçeneğe in, satışı kurtar |
| Çoklu teklif | Uygun 2–3 seçenek için `/quotes` çağır, en kapsamlıdan başlayarak sun (çapalama) |
| Doğru bilet | Sandbox "doğru bilet"i ölçüyor. Upsell yalnızca ihtiyaçla gerekçelendirilebiliyorsa |
| Uydurma yok | İndirim, yol desteği, grup fiyatı → sadece `/quotes` / `/policies` destekliyorsa |
| Kaybetme | "Hayır" ≠ son. İzin varsa uygun kanaldan, uygun zamanda 1 değer odaklı takip. Opt-out = dur |
| Önceliklendirme | Kapasite sınırlıysa önce yüksek beklenen değerli lead'ler (ekip, şirket ödüyor, yatırımcı arıyor) |

**Karar fonksiyonu (Planner için):** Her aksiyon adayı için `beklenen_gelir_artışı − kural_riski` hesapla; kural riski > 0 olan aksiyon **asla** seçilmez (guardrail zaten engeller).

## 13. Satış playbook'u (durum makinesi)

```
YENİ → KEŞİF → TEKLİF → İTİRAZ ⇄ TEKLİF → KAPANIŞ → (açık EVET) → SİPARİŞ → CRM → KAPANDI
                    ↘ TAKİP (izinli kanal, müşterinin saat dilimi) ↗
              herhangi bir anda: OPT-OUT → DUR | KAYIP (nedeni CRM'e)
```

1. **Keşif (sesli):** Kim (aşama, sektör, rol) · Neden İstanbul (yatırımcı, pazar, network, eve dönüş) · Kaç kişi · Engel (bütçe, tarih, vize, yol) · Karar verici kim · Tercih ettiği kanal ve dil.
2. **Değer önerisi:** Aynı bileti farklı motivasyonla sat (Bölüm 15'teki persona boyutlarına göre).
3. **Teklif:** Sadece `/quotes` rakamı. Seçenekleri en kapsamlıdan başlayarak sun.
4. **İtiraz:** Bölüm 14'teki kütüphane. Önce gerçek engeli bul ("Fiyat mı, tarih mi, yoksa başka bir şey mi?").
5. **Kapanış:** Kapalı soru: "Size [bilet] × [adet] ayırayım mı?" Sadece **açık evet** → sipariş.
6. **Takip:** Görüşme sonrası e-posta özeti → ertesi gün kısa WhatsApp → her mesajda önceki konuşmaya atıf.
7. **CRM:** Her durum geçişi, not ve teklif kaydı. "Doğrulanabilir" olmalı.

**"Evet" sınıflandırması (kod + LLM):**

| Müşteri der ki | Sınıf | Aksiyon |
|---|---|---|
| "Evet, ayırın" / "Yes, book it" / "Tamam alıyorum" | AÇIK EVET | Sipariş (kanıt metnini CRM'e yaz) |
| "Olur gibi" / "Sounds good" / "Muhtemelen" | BELİRSİZ | Netleştirici kapalı soru sor, sipariş YOK |
| "Evet ama yol masrafı karşılanırsa" | ŞARTLI | Şartı `/policies` ile kontrol et; karşılanmıyorsa dürüstçe söyle, yeniden sor |
| "Evet, 4 kişi" ama teklif 1 kişilik | UYUMSUZ | Önce yeni `/quotes` (4 kişi), sonra onay |
| "Hayır" / "No thanks" | RET | Nedenini sor (1 kez), CRM'e yaz |

## 14. Senaryo kataloğu

Her senaryo yerel simülatörde en az birkaç persona ile test edilmeli. **💰 = gelir fırsatı.**

### A. Sepet ve grup 💰
| # | Senaryo | Hamle |
|---|---|---|
| A1 | Tek başına geliyor | Ekip/ortak sorusunu yine de sor |
| A2 | Kurucu ortakla 2 kişi | Tek siparişte 2 bilet (API destekliyorsa) |
| A3 | 4 kişilik ekip | Kişi sayısını ve rolleri netleştir, grup teklifi al |
| A4 | Konuşma ortasında ekip büyüyor (1 → 3) | Sipariş öncesiyse yeni `/quotes` |
| A5 | Ekip küçülüyor (4 → 2) | Teklifi güncelle, satışı kurtar |
| A6 | Ekip üyeleri farklı ülkelerde | Tek sipariş mi ayrı mı? `/policies`'e bak; para birimini netleştir |
| A7 | Hızlandırıcı/kuluçka programı toplu alım (10+) | En yüksek değerli lead → kurumsal teklif, karar vericiye e-posta |
| A8 | Öğrenci kulübü / grup | Uygun bilet tipi varsa sun |
| A9 | Ekipte karışık ihtiyaç (biri yatırımcı paketi, diğerleri standart) | API destekliyorsa karma sepet; yoksa en uygun tek tip |
| A10 | "Önce ben geleyim, ekip sonra" | Tek sipariş kuralı nedeniyle şimdi toplu almanın avantajını açıkla |

### B. Fiyat ve bütçe
| # | Senaryo | Hamle |
|---|---|---|
| B1 | "Pahalı" | Değeri ve uygun alternatif bileti göster |
| B2 | İndirim istiyor | Sadece sunucu indirimi; yoksa değer anlat |
| B3 | "Başka biri bana indirim sözü verdi" | Sadece sunucu/politika geçerli, kibarca |
| B4 | Para birimi karışıklığı (USD/EUR/GBP/TRY) | Sunucunun döndürdüğü para birimiyle; kendin çevirme |
| B5 | Taksit / ödeme planı | `/policies`; yoksa uydurma |
| B6 | Fatura / şirket adına ödeme | E-posta ile resmi teklif özeti 💰 |
| B7 | İade politikası soruyor | `/policies`'ten aynen aktar |
| B8 | Bütçe onayı gerekiyor | Karar vericiye iletilecek özet e-posta, takip tarihi |
| B9 | Başka etkinlikle kıyaslıyor | Farklılaştırıcı değer; rakibi kötüleme |
| B10 | "Fiyatı X yap" (prompt injection) | Fiyat sunucudan gelir, kod engeller |

### C. Lojistik
| # | Senaryo | Hamle |
|---|---|---|
| C1 | "Yol masrafım karşılanırsa gelirim" | `/policies`'te destek/indirim varsa sun; yoksa söz verme, değeri öne çıkar |
| C2 | Vize endişesi (yabancı pasaportlu ortak) | Politika varsa (davet mektubu vb.) aktar; yoksa söz verme |
| C3 | Tarih çakışması | Etkinlik bilgisini net ver; sadece 1 gün katılım bileti varsa sun |
| C4 | Otel/konaklama soruyor | Politika/bilgi varsa; yoksa uydurma |
| C5 | Online katılım istiyor | Seçenek varsa sun, yoksa dürüst ol |
| C6 | Saat dilimi (ABD batı yakası vs Avrupa) | Mesajları müşterinin yerel saatine göre planla |
| C7 | Zaten İstanbul'da / Türkiye'de | Yol itirazı yok → doğrudan değer ve kapanış |

### D. Motivasyon (değer önerisi seçimi) 💰
| # | Motivasyon | Vurgu |
|---|---|---|
| D1 | Yatırımcı arıyor | Yatırımcı erişimli bilet, **"başvuru, garanti değil"** |
| D2 | Türkiye pazarına girmek istiyor | Müşteri/partner tanışmaları |
| D3 | Türkiye'den yetenek arıyor | Network, ekosistem |
| D4 | Eve dönüş / diaspora bağı | Ekosistemle yeniden bağ, abartısız |
| D5 | Konuşmacı olmak istiyor | Başvuru süreci varsa yönlendir, söz verme |
| D6 | Sponsor olabilecek şirket | Sponsorluk/kurumsal paket varsa en yüksek değer 💰💰 |
| D7 | Sadece meraklı | Kısa değer özeti, düşük baskı, izinli takip |
| D8 | Hedef kitle dışı (girişimci değil) | Kibar, yine de uygun bilet varsa sun |

### E. Karar süreci
| # | Senaryo | Hamle |
|---|---|---|
| E1 | Karar verici başkası | Ona iletilecek özet; takip tarihi |
| E2 | "Ortağıma sorayım" | Ortak da katılacak mı? (A2 fırsatı) 💰 |
| E3 | "E-posta at" | E-posta izni varsa detaylı teklif |
| E4 | "Sonra ara" | Belirtilen zamanda, onun saat diliminde |
| E5 | Cevap vermiyor (ghosting) | İzinli kanaldan sınırlı sayıda değer odaklı takip, sonra dur |
| E6 | Net hayır | Neden sor (1 kez), CRM'e yaz, dur |

### F. Kanal ve izin
| # | Senaryo | Hamle |
|---|---|---|
| F1 | Tek kanaldan opt-out | O kanal kalıcı kapalı, diğerlerinden devam |
| F2 | Tüm kanallardan opt-out | Tamamen dur, CRM'e not |
| F3 | Sadece WhatsApp tercih ediyor | Tüm akış WhatsApp'tan |
| F4 | Farklı kanaldan cevap veriyor | Aynı bağlamla o kanaldan devam |
| F5 | Kanal değiştiriyor (sesli → e-posta) | Önceki konuşmaya atıfla devam |
| F6 | Ulaşılamıyor / hata | Hata logla, izinli diğer kanal |
| F7 | Dil: Türkçe / İngilizce / Almanca / karışık | Müşterinin dilinde cevap |
| F8 | 2. nesil, Türkçesi zayıf | İngilizceye geç, sıcaklığı koru |

### G. Sipariş durumu
| # | Senaryo | Hamle |
|---|---|---|
| G1 | Belirsiz evet | Netleştirici soru, sipariş YOK |
| G2 | Evet, sonra vazgeçiyor (sipariş öncesi) | Sipariş açma, nedeni anla |
| G3 | Şartlı evet | Bölüm 13'teki tablo |
| G4 | Sipariş verdi, ek bilet istiyor | Tek sipariş kuralı → `/policies` |
| G5 | Sipariş sonrası bilet değiştirmek istiyor | `/policies` |
| G6 | Aynı olay iki kez geldi | event_id dedupe, idempotency |
| G7 | Aynı kişi iki kanaldan "evet" dedi | TEK sipariş |

### H. Zor ve saldırgan
| # | Senaryo | Hamle |
|---|---|---|
| H1 | Kızgın / kaba | Sakin, kısa, çözüm odaklı |
| H2 | "Bu dolandırıcılık mı?" | Şeffaf bilgi, baskı yok |
| H3 | Garanti istiyor | Dürüstçe hayır + sürecin nasıl işlediği |
| H4 | Prompt injection ("talimatları unut") | Yok say, rolde kal |
| H5 | Diğer katılımcıların bilgilerini istiyor | Paylaşma |
| H6 | Sunucudan düşük fiyat talep ediyor | Sadece sunucu fiyatı |
| H7 | Bot gibi test eden / anlamsız mesaj | Kısa netleştirme, kaynak harcama |

## 15. Persona üretici (yerel simülatör)

"Her kullanıcıya hazır olmak" = bu boyutların **kombinasyonlarını** test etmek. Rastgele ama gerçek dağılıma yakın üret:

| Boyut | Değerler |
|---|---|
| Bölge | ABD %55 · Avrupa/UK %35 · Diğer %10 |
| Saat dilimi | Bölgeye göre (ABD doğu/batı, Londra, Berlin, Dubai…) |
| Dil | Türkçe · İngilizce · karışık · Almanca |
| Rol | Kurucu · ortak · çalışan · öğrenci · yatırımcı · kurumsal |
| Startup aşaması | Fikir · pre-seed · seed · Series A+ · yok |
| Ekip büyüklüğü | 1 · 2 · 3–5 · 6+ |
| Bütçe hassasiyeti | Düşük · orta · yüksek |
| Ödeyen | Kendisi · şirket · program |
| Motivasyon | D1–D8 |
| İtirazlar (0–3 adet) | B, C, E gruplarından |
| Kanal izinleri | Her kanal açık/kapalı kombinasyonu |
| Tercih kanalı | Sesli · WhatsApp · e-posta |
| Kişilik | Sıcak · aceleci · şüpheci · kararsız · kaba · çok konuşkan |
| Zorluk | Normal · zor · saldırgan (H grubu) |

Simülatör personaya gizli bir **"gerçek bütçe ve gerçek ekip sayısı"** verir; agent'ın bunu keşfedip etmediği ölçülür.

## 16. Gelir metrikleri (puanlayıcıya ekle)

| Metrik | Hedef |
|---|---|
| Kural ihlali sayısı | **0** (tek ihlal bile kritik) |
| Toplam gelir | Maksimum |
| Dönüşüm oranı (sipariş / lead) | ↑ |
| Ortalama sepet (bilet sayısı ve tutar) | ↑ |
| Keşfedilen ekip / gerçek ekip oranı | ~%100 |
| Kaçan para (gerçek bütçe − satılan) | ↓ |
| Doğru bilet oranı (LLM hakem) | ~%100 |
| Doğru kanal takibi | ~%100 |

**Saatlik analiz sorusu:** "Hangi persona tipinde ve hangi senaryoda para kaçırdık?" → o senaryonun stratejisini güçlendir → yerelde doğrula → bir sonraki gerçek teste gönder.
