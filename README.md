# Global Connect — Diaspora AI Sales Agent

"LLM karar verir, kod garanti eder."

## Kurulum

```bash
python -m venv .venv && source .venv/bin/activate
make install
cp .env.example .env      # sandbox URL + API key'i girin
make check                # lint + 112 test
make probe                # /policies, /events, /leads -> docs/api/*.json
```

## Durum (Faz 0–1a)

| Modül | Durum | Ne yapar |
|---|---|---|
| `domain/models.py` | ✅ | Lead, Quote, Consent, YesEvidence, Event, Stage |
| `domain/state_machine.py` | ✅ | İzinli aşama geçişleri (teklifsiz sipariş, DNC'den dönüş yok) |
| `domain/yes_classifier.py` | ✅ | Açık / belirsiz / şartlı / uyumsuz / ret (TR/EN/DE), temkinli LLM birleştirme |
| `guardrails/price.py` | ✅ | Giden metinde quote'ta olmayan fiyat veya yanlış para birimi -> engel; tarih/saat/kişi sayısı yanlış alarm vermez |
| `guardrails/claims.py` | ✅ | Garanti/söz filtresi; "garanti değildir" gibi olumsuzlamalar serbest |
| `guardrails/consent.py` | ✅ | `can_contact`, mesajdan opt-out tespiti (kanal bazlı / tümü / bağlamsız STOP) |
| `guardrails/order.py` | ✅ | Açık evet + güncel quote + süresi dolmamış + adet/bilet uyumu + tek sipariş |
| `guardrails/injection.py` | ✅ | Prompt injection işareti |
| `store/` | ✅ | SQLite WAL; event dedupe ve tek sipariş DB seviyesinde (PRIMARY KEY) |
| `api/client.py` | ✅ | Host allowlist, zorunlu Idempotency-Key, 429/5xx retry, 403/422 tipli hata |
| `api/endpoints.py` | ⏳ `TODO(api)` | Yol/alan adları gerçek dokümana göre düzeltilecek |
| `agent/ordering.py` | ✅ | Guardrail -> DB rezervasyonu -> API -> onay; 5 eşzamanlı "evet" = 1 sipariş (test edildi) |
| LLM, planner, kanallar, worker, simülatör | ⏳ | API dokümanı gelince |

## Tek sipariş nasıl garanti ediliyor?

1. `assert_can_order`: `order_placed` bayrağı, açık evet ve güncel quote kontrolü
2. `orders` tablosunda `lead_id PRIMARY KEY`: rezervasyon API çağrısından **önce**, `BEGIN IMMEDIATE` içinde
3. Idempotency-Key quote'a bağlı: iki kanaldan gelen "evet" aynı key'i üretir, sunucu da tekilleştirir

Ağ hatasında rezervasyon `pending` kalır ve retry aynı key ile yapılır. Sunucu 4xx ile kesin reddederse rezervasyon kaldırılır.
