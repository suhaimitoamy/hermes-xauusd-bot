# Hermes Guardian (XAU/USD Smart Money Concept Bot) 🛡️

Proyek ini adalah *backend engine* berbasis Python untuk melakukan pemantauan (*monitoring*) dan ekstraksi data (*data ingestion*) khusus pada instrumen XAU/USD (Emas) menggunakan kaidah **Smart Money Concept (SMC) & Inner Circle Trader (ICT)**.

Dikembangkan oleh **Amy** dan asisten AI pribadinya (**Hermes**).

## 🚀 Fitur Utama
- **Data Ingestion Otomatis (`candle_engine.py`)**: Skrip untuk memanen data histori XAU/USD dari file CSV lokal maupun secara *real-time* via TwelveData API, lalu menyimpannya dalam database lokal berkecepatan tinggi (`SQLite`).
- **Market Structure Engine (`market_structure.py`)**: Penerjemahan murni dari logika *javascript* ke Python untuk mendeteksi secara otomatis:
  - *Swing Highs & Lows* (Fractal 3-bar)
  - *Break of Structure (BOS)* & *Change of Character (CHoCH)* dengan syarat validasi dominasi *body* (Displacement).
  - *Fair Value Gaps (FVG)* beserta pelacakan statusnya (*Fresh, Mitigated, Broken*).
  - *Order Blocks (OB)*
- **Hermes Guardian (`hermes_guardian.py`)**: Penjaga 24/7 (via *cron job*) yang secara senyap membaca data M5 terbaru, memproses logika Market Structure, dan seketika menembakkan alarm (Push Notification) ke Telegram jika ditemukan pergerakan valid.

## 🛠️ Persyaratan Sistem
- Python 3.10+
- SQLite3
- Akses ke TwelveData API
- Token Bot Telegram

## 📦 Penyangkalan (Disclaimer)
Ini adalah proyek sumber terbuka (Open Source) murni untuk tujuan **Edukasi & Analisis**. Proyek ini tidak melakukan *trading otomatis* (Eksekusi ke *broker*). Sistem ini hanya dirancang sebagai pengamat presisi tinggi (Analyst/Scout). 

---
*Didedikasikan untuk para trader intraday yang mengandalkan objektivitas matematika dalam membedah market.*
