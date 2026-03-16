# OMR Scanner — YKS Optik Form Okuyucu

Gerçek YKS (ÖSYM) optik formlarını tarayıp sonuçları JSON olarak döndüren web uygulaması.

## ✨ Özellikler

- **Pembe renk filtresi** — HSV renk uzayında pembe form ögelerini filtreler, sadece kurşun kalem izlerini okur
- **4 bölüm tespiti** — Türkçe, Sosyal Bilimler, Temel Matematik, Fen Bilimleri otomatik bulunur
- **PDF & görüntü desteği** — PNG, JPG, PDF, BMP, TIFF formatları desteklenir
- **Sürükle-bırak arayüz** — Modern, koyu tema, sekmeli bölüm gösterimi
- **JSON çıktı** — Her soru için seçilen şık, güven skoru ve detaylı oranlar

## 🛠️ Teknolojiler

| Bileşen | Teknoloji |
|---|---|
| Backend | Python, FastAPI, OpenCV, NumPy |
| Frontend | HTML, CSS, JavaScript (vanilla) |
| PDF İşleme | PyMuPDF (sistem bağımlılığı yok) |

## 📦 Kurulum

### Gereksinimler

- Python 3.10+

### Adımlar

```bash
# 1. Python bağımlılıklarını kur
pip install -r requirements.txt

# 2. Sunucuyu başlat
python -m uvicorn main:app --reload
```

Tarayıcıda **http://localhost:8000** adresini açın.

## 📁 Proje Yapısı

```
omr/
├── main.py                # FastAPI uygulaması
├── omr_processor.py       # OMR işleme motoru
├── requirements.txt       # Python bağımlılıkları
├── generate_test_form.py  # Test formu oluşturucu
└── static/
    ├── index.html         # Ana sayfa
    ├── style.css          # Stiller
    └── app.js             # Frontend mantığı
```

## 🔄 İşlem Hattı

```
Dosya Yükleme → PDF/Görüntü Okuma → HSV Pembe Filtresi → Bölüm Tespiti
    → Her bölüm için: Perspektif Düzeltme → HoughCircles → K-Means Grid
    → Doluluk Analizi → JSON Sonuç
```

## 📤 JSON Çıktı Formatı

```json
{
  "success": true,
  "mode": "multi_section",
  "sections": {
    "turkce": {
      "name": "Türkçe",
      "total_questions": 40,
      "answers": {
        "1": { "selected": "B", "confidence": 0.92, "all_ratios": { "A": 0.05, "B": 0.88, "C": 0.03, "D": 0.02, "E": 0.01 } }
      },
      "stats": { "answered": 38, "blank": 2, "multiple_marked": 0 }
    },
    "sosyal": { "..." : "..." },
    "matematik": { "..." : "..." },
    "fen": { "..." : "..." }
  },
  "total_stats": { "answered": 150, "blank": 8, "multiple_marked": 2 },
  "total_questions": 160
}
```

## 🧪 Test

```bash
# Test formu oluştur
python3 generate_test_form.py

# API'yi test et
curl -X POST -F "file=@test_form.png" http://localhost:8000/api/scan
```

## 📝 API

### `POST /api/scan`

Optik form dosyası yükler ve sonuçları döndürür.

| Parametre | Tip | Açıklama |
|---|---|---|
| `file` | `multipart/form-data` | PNG, JPG, PDF, BMP veya TIFF dosyası |

**Yanıt:** JSON — yukarıdaki çıktı formatına bakın.

## 📄 Lisans

MIT
