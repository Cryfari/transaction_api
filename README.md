## Setup
Dokumen ini menjelaskan langkah-langkah untuk melakukan pengaturan awal dan menjalankan proyek.
### 1. Buat dan Aktifkan Virtual Environment

- Untuk macOS/Linux:
```bash
# Membuat virtual environment
python3 -m venv venv

# Mengaktifkan virtual environment
source venv/bin/activate
```
- Untuk Windows:
```bash
# Membuat virtual environment
python -m venv venv

# Mengaktifkan virtual environment
.\venv\Scripts\activate
```

### 2. Instal Dependensi
Instal semua pustaka Python yang dibutuhkan oleh proyek dari file requirements.txt.
```bash
pip install -r requirements.txt
```

### 3. Jalankan Aplikasi FastAPI
- Untuk macOS/Linux:
```bash
./start.sh
```
- Untuk Windows:
```bash
start.bat
```

Aplikasi sekarang dapat diakses di http://127.0.0.1:8001.