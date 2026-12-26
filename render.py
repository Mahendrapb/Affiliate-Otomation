import os
import re
import json
import base64
import asyncio
import textwrap
import subprocess
import urllib.parse
import requests
import edge_tts
from PIL import Image, ImageDraw, ImageFont

# ==========================================
# 1. AMBIL DATA DARI GITHUB ACTIONS EVENT
# ==========================================
event_path = os.environ.get("GITHUB_EVENT_PATH", "")
payload = {}
if event_path and os.path.exists(event_path):
    with open(event_path, "r", encoding="utf-8") as f:
        event_data = json.load(f)
        payload = event_data.get("client_payload", {})

row_id = str(payload.get("id", "PRD-TEST")).strip()
nama_produk = str(payload.get("nama_produk", "Produk Rekomendasi")).strip()
hook = str(payload.get("hook", "Cek produk keren ini sekarang!")).strip()
skrip = str(payload.get("skrip", hook)).strip()
sheet_row = payload.get("row", 2)

gas_url = os.environ.get("GAS_UPLOAD_URL", "").strip()
shopee_aff_id = os.environ.get("SHOPEE_AFFILIATE_ID", "").strip()

# Rakit Link Affiliate Shopee otomatis
encoded_produk = urllib.parse.quote(nama_produk)
if shopee_aff_id:
    link_affiliate = f"https://shopee.co.id/search?keyword={encoded_produk}&af_id={shopee_aff_id}"
else:
    link_affiliate = f"https://shopee.co.id/search?keyword={encoded_produk}"

print(f"Memproses: {row_id} | Produk: {nama_produk}")

# ==========================================
# 2. PEMBERSIH TEKS & FONT HELPER
# ==========================================
def clean_text(t: str) -> str:
    # Hapus emoji / simbol non-BMP yang tidak didukung font standar Linux
    t = re.sub(r"[^\x00-\x7F\u00C0-\u024F\u2000-\u206F]+", " ", str(t))
    t = re.sub(r"\s+", " ", t).strip()
    return t

def load_font(size: int, bold: bool = False):
    candidates = [
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf" if bold else "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf" if bold else "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf",
    ]
    for path in candidates:
        if os.path.exists(path):
            return ImageFont.truetype(path, size)
    return ImageFont.load_default()

def split_sentences(text: str):
    cleaned = clean_text(text)
    parts = [p.strip() for p in re.split(r"(?<=[.!?])\s+", cleaned) if p.strip()]
    if not parts:
        return [cleaned] if cleaned else ["Produk pilihan terbaik untuk kamu."]
    # Gabungkan kalimat terlalu pendek agar pergantian slide nyaman dilihat
    merged = []
    for p in parts:
        if merged and len(merged[-1]) < 45:
            merged[-1] = merged[-1] + " " + p
        else:
            merged.append(p)
    return merged[:6]  # Maksimal 6 slide agar transisi tetap rapi

# ==========================================
# 3. BUAT AUDIO VOICEOVER (EDGE-TTS)
# ==========================================
voice_text = clean_text(skrip)
audio_file = "voice.mp3"

async def generate_voice():
    communicate = edge_tts.Communicate(voice_text, "id-ID-GadisNeural", rate="+5%")
    await communicate.save(audio_file)

asyncio.run(generate_voice())

# Hitung durasi audio asli via ffprobe
def get_duration(path: str) -> float:
    cmd = [
        "ffprobe", "-v", "error", "-show_entries", "format=duration",
        "-of", "default=noprint_wrappers=1:nokey=1", path
    ]
    res = subprocess.run(cmd, capture_output=True, text=True)
    try:
        return max(float(res.stdout.strip()), 3.0)
    except Exception:
        return 15.0

total_duration = get_duration(audio_file)
print(f"Durasi voiceover: {total_duration:.2f} detik")

# ==========================================
# 4. BUAT GAMBAR SLIDE DINAMIS (1080x1920)
# ==========================================
W, H = 1080, 1920

# Palet warna modern & kontras tinggi (mudah dibaca di layar HP)
BG_TOP = (15, 23, 42)      # Dark Slate Blue
BG_BOTTOM = (30, 41, 59)   # Slate
ACCENT = (250, 204, 21)    # Kuning Cerah (CTA / Highlight)
ACCENT_2 = (56, 189, 248)  # Biru Muda
CARD_BG = (255, 255, 255)  # Kartu putih bersih
TEXT_DARK = (15, 23, 42)
TEXT_MUTED = (71, 85, 105)
TEXT_WHITE = (248, 250, 252)
