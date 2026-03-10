# RumeLiLM

### *Pivot Paşa ile Veriye Soru Sor*

> Excel formülü bilmeden, pivot table kurmadan — sadece Türkçe yaz, Pivot Paşa analiz etsin.

![RumeLiLM Arayüz](screenshot.png)


## Özellikler

- **Türkçe Doğal Dil Komutları** — "Fiyat sütununu büyükten küçüğe sırala", "Toplam KDV tutarı nedir?" gibi sorgular
- **Excel & CSV Desteği** — .xlsx ve .csv dosyalarını yükle, analiz et, düzenle
- **Analiz & Düzenleme Modları** — Sadece analiz yap ya da tabloyu doğrudan değiştir
- ↩**Versiyon Kontrolü** — Undo/Redo ile her değişikliği geri al
- **Onay Sistemi** — Değişikliği uygulamadan önce önizle
- **Pivot Paşa** — AWS Bedrock üzerinde çalışan Claude destekli akıllı asistan

## Kurulum

### Gereksinimler

- Python 3.10+
- AWS hesabı (Bedrock Claude erişimi)

### Adımlar

```bash
# 1. Repo'yu klonla
git clone https://github.com/kullanici_adin/RumeLiLM.git
cd RumeLiLM

# 2. Sanal ortam oluştur
python -m venv .venv
source .venv/bin/activate  # macOS/Linux
# .venv\Scripts\activate   # Windows

# 3. Paketleri yükle
pip install -r requirements.txt

# 4. .env dosyası oluştur
cp .env.example .env
# .env dosyasını kendi AWS bilgilerinle doldur
```

### .env Yapılandırması

```env
AWS_ACCESS_KEY_ID=your_access_key
AWS_SECRET_ACCESS_KEY=your_secret_key
AWS_DEFAULT_REGION=us-east-1
BEDROCK_MODEL_ID=anthropic.claude-3-haiku-20240307-v1:0
LLM_MAX_TOKENS=2000
LLM_TEMPERATURE=0.2
```

---

## Çalıştırma

```bash
uvicorn app:app --reload --port 8000
```

Tarayıcıda aç: http://localhost:8000

## Kullanım

1. Excel veya CSV dosyanı yükle
2. **Analiz** veya **Düzenleme** modunu seç
3. Türkçe komutunu yaz:

```
"Toplam satır sayısı kaç?"
"Fiyat sütununu büyükten küçüğe sırala"
"Durum = Ödendi olanları filtrele"
"Yeni bir Toplam sütunu ekle, Fiyat × Adet olsun"
"Bu ay en yüksek gider kalemi nedir?"
```

---

## Proje Yapısı

```
RumeLiLM/
├── app.py          # FastAPI uygulaması
├── excel_ops.py    # Pandas işlemleri ve LLM entegrasyonu
├── llm_helper.py   # AWS Bedrock Claude bağlantısı
├── storage.py      # Lokal dosya depolama
├── history.py      # Event logging
├── templates/      # HTML şablonları
├── static/         # CSS, JS dosyaları
└── data/           # Yüklenen dosyalar ve versiyonlar
```

## API Endpoints

| Endpoint | Method | Açıklama |
|----------|--------|----------|
| `/` | GET | Ana sayfa |
| `/upload` | POST | Dosya yükleme |
| `/chat` | POST | Komut gönderme |
| `/confirm` | POST | Değişikliği onayla/reddet |
| `/undo` | POST | Geri al |
| `/redo` | POST | İleri al |
| `/download/{file_id}` | GET | Dosyayı indir |
| `/history` | GET | İşlem geçmişi |

## Lisans

MIT
