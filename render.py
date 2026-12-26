import os
import re
import json
import base64
import asyncio
import textwrap
import subprocess
import urllib.parse
import urllib.request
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

if not payload and os.environ.get("CONTENT_PAYLOAD"):
    payload = json.loads(os.environ.get("CONTENT_PAYLOAD"))

id_produk = str(payload.get("id_produk") or payload.get("id", "PRD-TEST")).strip()
nama_produk = str(payload.get("nama_produk", "Produk Rekomendasi")).strip()
pilihan_opsi = str(payload.get("pilihan_opsi", "Opsi 1")).strip()
link_aset = str(payload.get("link_aset_produk", "")).strip()
skrip_utama = str(payload.get("skrip", payload.get("hook", ""))).strip()
storyboard_data = payload.get("storyboard", [])  # Bisa berupa list of dicts atau string
sheet_row = payload.get("row", 2)

gas_url = os.environ.get("GAS_UPLOAD_URL", "").strip()
shopee_aff_id = os.environ.get("SHOPEE_AFFILIATE_ID", "").strip()

encoded_produk = urllib.parse.quote(nama_produk)
if shopee_aff_id:
    link_affiliate = f"https://shopee.co.id/search?keyword={encoded_produk}&af_id={shopee_aff_id}"
else:
    link_affiliate = f"https://shopee.co.id/search?keyword={encoded_produk}"

print(f"Memproses: {id_produk} | Produk: {nama_produk} | Opsi: {pilihan_opsi}")

# ==========================================
# 2. HELPER PEMBERSIH TEKS & FONT
# ==========================================
W, H = 1080, 1920
FPS = 25

FORBIDDEN_LABELS = ["HOOK:", "HOOK", "REKOMENDASI", "CTA:", "ID:", "BURUAN CEK!", "SLIDE"]

def clean_text(t: str) -> str:
    t = re.sub(r"[^\x00-\x7F\u00C0-\u024F\u2000-\u206F]+", " ", str(t))
    for lbl in ["HOOK:", "CTA:", "AUDIO:", "VISUAL:", "TEKS:"]:
        t = re.sub(re.escape(lbl), "", t, flags=re.IGNORECASE)
    t = re.sub(r"\s+", " ", t).strip()
    return t

def load_font(size: int, bold: bool = True):
    candidates = [
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf" if bold else "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf" if bold else "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf",
    ]
    for path in candidates:
        if os.path.exists(path):
            return ImageFont.truetype(path, size)
    return ImageFont.load_default()

def get_duration(path: str) -> float:
    cmd = [
        "ffprobe", "-v", "error", "-show_entries", "format=duration",
        "-of", "default=noprint_wrappers=1:nokey=1", path
    ]
    res = subprocess.run(cmd, capture_output=True, text=True)
    try:
        return max(float(res.stdout.strip()), 1.0)
    except Exception:
        return 3.0

# ==========================================
# 3. SIAPKAN DAFTAR ADEGAN (SCENES)
# ==========================================
scenes = []
if isinstance(storyboard_data, list) and len(storyboard_data) > 0:
    for item in storyboard_data:
        audio_txt = clean_text(item.get("audio", ""))
        sub_txt = clean_text(item.get("teks", audio_txt))
        if audio_txt:
            scenes.append({"audio": audio_txt, "teks": sub_txt})
else:
    # Jika belum berbentuk array JSON, pecah kalimat bersih dari skrip_utama
    cleaned = clean_text(skrip_utama)
    parts = [p.strip() for p in re.split(r"(?<=[.!?])\s+", cleaned) if p.strip()]
    for p in parts:
        scenes.append({"audio": p, "teks": p})

if not scenes:
    scenes = [{"audio": clean_text(nama_produk), "teks": clean_text(nama_produk)}]

# ==========================================
# 4. UNDUH / SIAPKAN ASET PRODUK ASLI
# ==========================================
aset_path = "aset_produk.jpg"
has_real_asset = False

if link_aset and link_aset.startswith("http"):
    try:
        print(f"Mengunduh aset produk asli dari: {link_aset}")
        req = urllib.request.Request(link_aset, headers={"User-Agent": "Mozilla/5.0"})
        with urllib
