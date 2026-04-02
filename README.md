# YT Automate: AI-Powered YouTube Pipeline

Proyek ini adalah sistem produksi video YouTube otomatis (end-to-end) yang dirancang untuk niche **Geopolitik Global** dalam **Bahasa Inggris**.

## Prasyarat

Sebelum menjalankan proyek ini, pastikan Anda memiliki:
1. **Python 3.11+**
2. **FFmpeg** (untuk rendering video)
3. **API Keys**:
   - [Tavily](https://tavily.com/) (Riset)
   - [Anthropic](https://anthropic.com/) (Claude 3.5 Sonnet)
   - [ElevenLabs](https://elevenlabs.io/) (TTS Premium) atau [Edge TTS](https://github.com/rany2/edge-tts) (Free fallback)
   - [Pexels](https://www.pexels.com/api/) (B-Roll)
   - [YouTube Data API v3](https://developers.google.com/youtube/v3) (Upload)

## Instalasi

1. **Clone repository dan masuk ke direktori**:
   ```bash
   cd yt_automate
   ```

2. **Buat Virtual Environment (Opsional)**:
   ```bash
   python -m venv venv
   source venv/bin/activate  # Linux/Mac
   # atau
   .\venv\Scripts\activate     # Windows
   ```

3. **Install Dependensi**:
   ```bash
   pip install -r requirements.txt
   ```

4. **Konfigurasi Environment Terakhir**:
   Salin file `.env.example` menjadi `.env` dan isi semua API Key yang diperlukan.
   ```bash
   cp .env.example .env
   ```
   Pastikan juga `config.yaml` sudah sesuai dengan preferensi Anda.

---

## Cara Menjalankan Pipeline

Sistem ini memiliki 3 fase utama dalam operasionalnya:

### 1. Menjalankan Pipeline (Research -> Script -> Produce)
Gunakan perintah ini untuk memulai riset topik, menulis skrip, dan merender video. Video yang dihasilkan akan masuk ke `review_queue/`.
```bash
python -m src.main
```

### 2. Manual Review (Penting!)
Sesuai PRD, semua video harus di-review secara manual sebelum di-upload. Jalankan alat CLI untuk melihat preview dan menyetujui video.
```bash
python -m src.stage_4_review.review_cli
```
*Gunakan tombol `A` untuk Approve atau `R` untuk Reject.*

### 3. Upload Video yang Disetujui
Setelah video disetujui di Stage 2, jalankan perintah ini untuk meng-upload semua video yang berstatus "Approved" ke YouTube.
```bash
python -m src.main --upload
```

---

## Opsi Docker (Alternatif)

Jika Anda ingin menjalankan sistem di dalam container:

1. **Build & Run dengan Docker Compose**:
   ```bash
   docker-compose up --build
   ```

---

## Struktur Output
- `output/`: Berisi hasil mentah per pipeline (audio, subtitle, berita mentah, dll).
- `review_queue/`: Berisi video yang siap untuk di-review secara manual.
- `secrets/`: Tempat menyimpan token OAuth YouTube secara aman.

---

## Lisensi
Private / Internal Use.
