@echo off
REM Menetapkan judul untuk jendela command prompt utama ini
title Proses Manajer (Ngrok + Uvicorn)

echo Memulai server Uvicorn dan Ngrok di jendela terpisah...
echo.

REM Jalankan ngrok di jendela baru dengan judul "Ngrok"
start "Ngrok" ngrok http --domain=positive-lark-meet.ngrok-free.app 8001

REM Jalankan uvicorn di jendela baru dengan judul "Uvicorn"
start "Uvicorn" uvicorn main:app --port 8001 --reload

echo.
echo =================================================================
echo.
echo Server Uvicorn dan Ngrok sekarang berjalan.
echo.
echo UNTUK MENGHENTIKAN SEMUA PROSES:
echo Cukup tutup kedua jendela baru ("Ngrok" dan "Uvicorn")
echo dan jendela ini.
echo.
echo =================================================================
echo.

REM Tahan jendela ini agar tidak langsung tertutup
pause
