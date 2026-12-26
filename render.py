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

# Fallback jika dikirim lewat env CONTENT_PAYLOAD
if not payload and os.environ.get("CONTENT_PAYLOAD"):
    payload = json.loads(os.environ.get("CONTENT_PAYLOAD"))

row_id = str(payload.get("id", "PRD-TEST")).strip()
nama_produk = str(payload.get("nama_produk", "Produk Rekomendasi")).strip()
hook = str(payload.get("hook", "Cek produk keren ini sekarang!")).strip()
skrip = str(payload.get("skrip", hook)).strip()
sheet_row = payload.get("row", 2)

gas_url = os.environ.get("GAS_UPLOAD_URL", "").strip()
shopee_aff_id = os.environ.get("SHOPEE_AFFILIATE_ID", "").strip()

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
    merged = []
    for p in parts:
        if merged and len(merged[-1]) < 45:
            merged[-1] = merged[-1] + " " + p
        else:
            merged.append(p)
    return merged[:6]

# ==========================================
# 3. BUAT AUDIO VOICEOVER (EDGE-TTS)
# ==========================================
voice_text = clean_text(skrip)
audio_file = "voice.mp3"

async def generate_voice():
    communicate = edge_tts.Communicate(voice_text, "id-ID-GadisNeural", rate="+5%")
    await communicate.save(audio_file)

asyncio.run(generate_voice())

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

BG_TOP = (15, 23, 42)
BG_BOTTOM = (30, 41, 59)
ACCENT = (250, 204, 21)
ACCENT_2 = (56, 189, 248)
CARD_BG = (255, 255, 255)
TEXT_DARK = (15, 23, 42)
TEXT_MUTED = (71, 85, 105)
TEXT_WHITE = (248, 250, 252)

def draw_gradient(img: Image.Image, c1, c2):
    draw = ImageDraw.Draw(img)
    for y in range(H):
        r = int(c1[0] + (c2[0] - c1[0]) * (y / H))
        g = int(c1[1] + (c2[1] - c1[1]) * (y / H))
        b = int(c1[2] + (c2[2] - c1[2]) * (y / H))
        draw.line([(0, y), (W, y)], fill=(r, g, b))

def make_slide(filename: str, badge: str, main_text: str, slide_idx: int, total_slides: int, is_hook=False, is_cta=False):
    img = Image.new("RGB", (W, H), BG_TOP)
    draw_gradient(img, BG_TOP, BG_BOTTOM)
    draw = ImageDraw.Draw(img)

    font_badge = load_font(38, bold=True)
    font_title = load_font(46, bold=True)
    font_main = load_font(62 if is_hook else 54, bold=True)
    font_sub = load_font(38, bold=False)
    font_cta = load_font(48, bold=True)

    produk_wrap = textwrap.wrap(clean_text(nama_produk), width=32)[:2]
    y_top = 120
    for line in produk_wrap:
        bbox = draw.textbbox((0, 0), line, font=font_title)
        tw = bbox[2] - bbox[0]
        draw.text(((W - tw) // 2, y_top), line, fill=ACCENT_2, font=font_title)
        y_top += 60

    card_x1, card_y1, card_x2, card_y2 = 70, 380, W - 70, 1460
    draw.rounded_rectangle([card_x1, card_y1, card_x2, card_y2], radius=48, fill=CARD_BG)

    badge_color = ACCENT if (is_hook or is_cta) else ACCENT_2
    bw = draw.textbbox((0, 0), badge, font=font_badge)[2] + 64
    bx1 = (W - bw) // 2
    by1 = card_y1 - 36
    draw.rounded_rectangle([bx1, by1, bx1 + bw, by1 + 76], radius=38, fill=badge_color)
    draw.text((bx1 + 32, by1 + 16), badge, fill=TEXT_DARK, font=font_badge)

    wrapped = textwrap.wrap(clean_text(main_text), width=20 if is_hook else 24)
    line_h = 84 if is_hook else 76
    total_th = len(wrapped) * line_h
    y_text = card_y1 + (card_y2 - card_y1 - total_th) // 2

    for line in wrapped:
        bbox = draw.textbbox((0, 0), line, font=font_main)
        tw = bbox[2] - bbox[0]
        draw.text(((W - tw) // 2, y_text), line, fill=TEXT_DARK, font=font_main)
        y_text += line_h

    dot_y = card_y2 + 65
    dot_gap = 40
    start_x = (W - (total_slides - 1) * dot_gap) // 2
    for i in range(total_slides):
        cx = start_x + i * dot_gap
        r = 12 if i == slide_idx else 8
        color = ACCENT if i == slide_idx else (100, 116, 139)
        draw.ellipse([cx - r, dot_y - r, cx + r, dot_y + r], fill=color)

    cta_label = "CEK KERANJANG KUNING!" if is_cta else "Link Produk di Bio / Komentar"
    cta_y1, cta_y2 = 1600, 1730
    draw.rounded_rectangle([120, cta_y1, W - 120, cta_y2], radius=65, fill=ACCENT)
    bbox = draw.textbbox((0, 0), cta_label, font=font_cta)
    tw = bbox[2] - bbox[0]
    draw.text(((W - tw) // 2, cta_y1 + 38), cta_label, fill=TEXT_DARK, font=font_cta)

    footer = f"ID: {row_id}"
    fw = draw.textbbox((0, 0), footer, font=font_sub)[2]
    draw.text(((W - fw) // 2, 1790), footer, fill=(148, 163, 184), font=font_sub)

    img.save(filename, "PNG")

kalimat_list = split_sentences(skrip)
slides_data = [("HOOK", hook, True, False)]
for i, k in enumerate(kalimat_list):
    is_last = (i == len(kalimat_list) - 1)
    badge = "REKOMENDASI" if not is_last else "BURUAN CEK!"
    slides_data.append((badge, k, False, is_last))

slide_files = []
for idx, (badge, text, is_hook, is_cta) in enumerate(slides_data):
    fname = f"slide_{idx}.png"
    make_slide(fname, badge, text, idx, len(slides_data), is_hook=is_hook, is_cta=is_cta)
    slide_files.append(fname)

# ==========================================
# 5. RENDER VIDEO MP4 DINAMIS (ZOOMPAN + PROGRESS BAR)
# ==========================================
FPS = 25
dur_per_slide = total_duration / len(slide_files)
clip_files = []

for idx, img_path in enumerate(slide_files):
    clip_path = f"clip_{idx}.mp4"
    frames = max(int(dur_per_slide * FPS), FPS)
    vf = (
        f"scale=1200:-1,"
        f"zoompan=z='min(zoom+0.0008,1.08)':d={frames}:x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':s={W}x{H}:fps={FPS},"
        f"format=yuv420p"
    )
    cmd = [
        "ffmpeg", "-y", "-loop", "1", "-i", img_path,
        "-vf", vf,
        "-t", f"{dur_per_slide:.3f}",
        "-c:v", "libx264", "-preset", "veryfast", "-crf", "23",
        clip_path
    ]
    subprocess.run(cmd, check=True)
    clip_files.append(clip_path)

with open("concat.txt", "w", encoding="utf-8") as f:
    for c in clip_files:
        f.write(f"file '{c}'\n")

joined_video = "joined.mp4"
subprocess.run([
    "ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", "concat.txt",
    "-c", "copy", joined_video
], check=True)

output_mp4 = f"{row_id}.mp4"
progress_filter = (
    f"drawbox=x=0:y=0:w=iw:h=14:color=white@0.25:t=fill,"
    f"drawbox=x=0:y=0:w='iw*min(t/{total_duration:.3f},1)':h=14:color=#FACC15:t=fill"
)
subprocess.run([
    "ffmpeg", "-y",
    "-i", joined_video,
    "-i", audio_file,
    "-vf", progress_filter,
    "-c:v", "libx264", "-preset", "veryfast", "-crf", "23",
    "-c:a", "aac", "-b:a", "128k",
    "-shortest", "-movflags", "+faststart",
    output_mp4
], check=True)

print(f"Video dinamis selesai dirender: {output_mp4}")

# ==========================================
# 6. UPLOAD KE GOOGLE DRIVE (DRIVEUPLOADER.GS)
# ==========================================
if gas_url:
    with open(output_mp4, "rb") as f:
        b64_video = base64.b64encode(f.read()).decode("utf-8")

    upload_payload = {
        "filename": output_mp4,
        "mimeType": "video/mp4",
        "base64": b64_video,
        "data": b64_video,
        "fileBase64": b64_video,
        "row": sheet_row,
        "linkAffiliate": link_affiliate
    }
    print("Mengunggah video ke Google Drive...")
    req = urllib.request.Request(
        gas_url,
        data=json.dumps(upload_payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST"
    )
    with urllib.request.urlopen(req, timeout=180) as resp:
        print(f"Status Upload: {resp.status}")
        print(f"Respon Server: {resp.read().decode('utf-8')[:500]}")
else:
    print("PERINGATAN: GAS_UPLOAD_URL belum diisi, melewati upload.")
