#!/bin/bash

# Jalankan ngrok di latar belakang
ngrok http --domain=positive-lark-meet.ngrok-free.app 8001 &

# Jalankan uvicorn di latar belakang
uvicorn main:app --port 8001 --reload &

# Tunggu sampai salah satu proses dihentikan
wait -n

# Hentikan semua proses anak saat skrip dihentikan
kill $(jobs -p)