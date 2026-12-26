import asyncio
import base64
import json
import os
import re
import subprocess
import urllib.parse
import asyncio
import base64
import json
import os
import re
import subprocess
import textwrap
import urllib.parse
import urllib.request
import edge_tts
from PIL import Image, ImageDraw, ImageFont

payload = json.loads(os.environ.get("CONTENT_PAYLOAD", "{}"))
row_id = payload.get("id", "PRD-TEST")
nama_produk = payload.get("nama_produk", "Rekomendasi Produk Terbaik")
hook = payload.get("hook", "Cek produk rekomendasi ini!")
skrip = payload.get("skrip", "Ini adalah video uji coba otomatis.")
cta = "Cek link di bio / deskripsi!"

audio_file = "voice.mp3"
bg_image = "frame.png"
output_video = f"{row_id}.mp4"
upload_url = os.environ.get("GAS_UPLOAD_URL", "")
shopee_aff_id = os.environ.get("SHOPEE_AFFILIATE_ID", "")

link_affiliate = ""
if shopee_aff_id and nama_produk:
    query = urllib.parse.quote(nama_produk)
    link_affiliate = f"https://shopee.co.id/search?keyword={query}&af_id={shopee_aff_id}"

def bersihkan_teks(teks):
    teks = re.sub(r"[^a-zA-Z0-9\s.,?!&-]", "", str(teks))
    return re.sub(r"\s+", " ", teks).strip()

async def buat_suara():
    voice = "id-ID-GadisNeural"
    teks_suara = skrip.strip() if skrip.strip() else "Ini adalah video uji coba otomatis."
    communicate = edge_tts.Communicate(teks_suara, voice)
    await communicate.save(audio_file)
    if not os.path.exists(audio_file) or os.path.getsize(audio_file) == 0:
        raise RuntimeError("Audio Edge-TTS gagal dibuat (0 KB).")

def buat_gambar_slide():
    W, H = 1080, 1920
    img = Image.new("RGB", (W, H), (15, 23, 42))
    draw = ImageDraw.Draw(img)

    # Gradasi latar modern (gelap biru -> slate)
    for y in range(H):
        r = int(15 + (30 - 15) * (y / H))
        g = int(23 + (41 - 23) * (y / H))
        b = int(42 + (59 - 42) * (y / H))
        draw.line([(0, y), (W, y)], fill=(r, g, b))

    # Load font bawaan Linux (DejaVuSans-Bold)
    font_path_bold = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
    font_path_reg = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
    font_badge = ImageFont.truetype(font_path_bold, 38)
    font_hook = ImageFont.truetype(font_path_bold, 68)
    font_prod = ImageFont.truetype(font_path_reg, 46)
    font_cta = ImageFont.truetype(font_path_bold, 44)

    # 1. Badge atas
    badge_text = "REKOMENDASI PILIHAN"
    bbox = draw.textbbox((0, 0), badge_text, font=font_badge)
    bw, bh = bbox[2] - bbox[0], bbox[3] - bbox[1]
    bx, by = (W - bw) // 2, 260
    draw.rounded_rectangle([bx - 40, by - 20, bx + bw + 40, by + bh + 20], radius=40, fill=(239, 68, 68))
    draw.text((bx, by), badge_text, font=font_badge, fill=(255, 255, 255))

    # 2. Kartu tengah untuk Hook & Nama Produk
    draw.rounded_rectangle([70, 480, W - 70, 1320], radius=40, fill=(30, 41, 59), outline=(71, 85, 105), width=4)

    hook_bersih = bersihkan_teks(hook) or "Cek Produk Keren Ini!"
    hook_lines = textwrap.wrap(hook_bersih, width=22)[:5]
    y_text = 580
    for line in hook_lines:
        lb = draw.textbbox((0, 0), line, font=font_hook)
        lw, lh = lb[2] - lb[0], lb[3] - lb[1]
        draw.text(((W - lw) // 2, y_text), line, font=font_hook, fill=(255, 255, 255))
        y_text += lh + 26

    # Garis pemisah tipis
    draw.line([(200, 1060), (W - 200, 1060)], fill=(100, 116, 139), width=3)

    # Nama produk di bawah garis
    prod_bersih = bersihkan_teks(nama_produk)[:65]
    prod_lines = textwrap.wrap(prod_bersih, width=28)[:2]
    y_prod = 1110
    for line in prod_lines:
        lb = draw.textbbox((0, 0), line, font=font_prod)
        lw, lh = lb[2] - lb[0], lb[3] - lb[1]
        draw.text(((W - lw) // 2, y_prod), line, font=font_prod, fill=(203, 213, 225))
        y_prod += lh + 16

    # 3. Tombol CTA Kuning di bawah
    cta_bersih = bersihkan_teks(cta)
    cb = draw.textbbox((0, 0), cta_bersih, font=font_cta)
    cw, ch = cb[2] - cb[0], cb[3] - cb[1]
    cx, cy = (W - cw) // 2, 1520
    draw.rounded_rectangle([cx - 50, cy - 30, cx + cw + 50, cy + ch + 30], radius=50, fill=(250, 204, 21))
    draw.text((cx, cy), cta_bersih, font=font_cta, fill=(15, 23, 42))

    img.save(bg_image)

def render_video():
    buat_gambar_slide()
    cmd = [
        "ffmpeg", "-y",
        "-loop", "1", "-i", bg_image,
        "-i", audio_file,
        "-c:v", "libx264", "-preset", "ultrafast", "-tune", "stillimage",
        "-c:a", "aac", "-b:a", "192k",
        "-pix_fmt", "yuv420p", "-movflags", "+faststart", "-shortest",
        output_video
    ]
    subprocess.run(cmd, check=True)
    ukuran = os.path.getsize(output_video) if os.path.exists(output_video) else 0
    print(f"Video selesai dibuat: {output_video} ({ukuran} bytes)")
    if ukuran == 0:
        raise RuntimeError("File video MP4 hasil render berukuran 0 KB.")

def upload_ke_drive():
    if not upload_url:
        print("GAS_UPLOAD_URL belum diisi, melewati upload.")
        return
    with open(output_video, "rb") as f:
        b64 = base64.b64encode(f.read()).decode("utf-8")
    data = json.dumps({
        "id": row_id,
        "filename": output_video,
        "file_base64": b64,
        "link_affiliate": link_affiliate
    }).encode("utf-8")
    req = urllib.request.Request(
        upload_url,
        data=data,
        headers={"Content-Type": "application/json"},
        method="POST"
    )
    with urllib.request.urlopen(req) as res:
        print("Respon Drive:", res.read().decode("utf-8"))

if __name__ == "__main__":
    asyncio.run(buat_suara())
    render_video()
    upload_ke_drive()
import urllib.request
import edge_tts

payload = json.loads(os.environ.get("CONTENT_PAYLOAD", "{}"))
row_id = payload.get("id", "PRD-TEST")
nama_produk = payload.get("nama_produk", "")
hook = payload.get("hook", "Cek produk rekomendasi ini!")
skrip = payload.get("skrip", "Ini adalah video uji coba otomatis.")
cta = "Cek link di bio / deskripsi!"

audio_file = "voice.mp3"
output_video = f"{row_id}.mp4"
upload_url = os.environ.get("GAS_UPLOAD_URL", "")
shopee_aff_id = os.environ.get("SHOPEE_AFFILIATE_ID", "")

link_affiliate = ""
if shopee_aff_id and nama_produk:
    query = urllib.parse.quote(nama_produk)
    link_affiliate = f"https://shopee.co.id/search?keyword={query}&af_id={shopee_aff_id}"

def bersihkan_teks(teks):
    # Hapus karakter khusus yang sering bikin FFmpeg drawtext error/0 KB
    teks = re.sub(r"[^a-zA-Z0-9\s.,?!-]", "", str(teks))
    return re.sub(r"\s+", " ", teks).strip()

async def buat_suara():
    voice = "id-ID-GadisNeural"
    teks_suara = skrip.strip() if skrip.strip() else "Ini adalah video uji coba otomatis."
    communicate = edge_tts.Communicate(teks_suara, voice)
    await communicate.save(audio_file)
    if not os.path.exists(audio_file) or os.path.getsize(audio_file) == 0:
        raise RuntimeError("Audio Edge-TTS gagal dibuat (0 KB).")

def render_video():
    teks_aman = bersihkan_teks(hook)[:60] or "Rekomendasi Produk Terbaik"
    cta_aman = bersihkan_teks(cta)
    cmd = [
        "ffmpeg", "-y",
        "-f", "lavfi", "-i", "color=c=0x111827:s=1080x1920:r=30",
        "-i", audio_file,
        "-vf", (
            f"drawtext=text='{teks_aman}':fontcolor=white:fontsize=56:"
            f"x=(w-text_w)/2:y=(h-text_h)/2-100:box=1:boxcolor=black@0.5:boxborderw=20,"
            f"drawtext=text='{cta_aman}':fontcolor=yellow:fontsize=44:"
            f"x=(w-text_w)/2:y=h-300"
        ),
        "-c:v", "libx264", "-preset", "ultrafast", "-tune", "stillimage",
        "-c:a", "aac", "-b:a", "192k",
        "-pix_fmt", "yuv420p", "-movflags", "+faststart", "-shortest",
        output_video
    ]
    subprocess.run(cmd, check=True)
    ukuran = os.path.getsize(output_video) if os.path.exists(output_video) else 0
    print(f"Video selesai dibuat: {output_video} ({ukuran} bytes)")
    if ukuran == 0:
        raise RuntimeError("File video MP4 hasil render berukuran 0 KB.")

def upload_ke_drive():
    if not upload_url:
        print("GAS_UPLOAD_URL belum diisi, melewati upload.")
        return
    with open(output_video, "rb") as f:
        b64 = base64.b64encode(f.read()).decode("utf-8")
    data = json.dumps({
        "id": row_id,
        "filename": output_video,
        "file_base64": b64,
        "link_affiliate": link_affiliate
    }).encode("utf-8")
    req = urllib.request.Request(
        upload_url,
        data=data,
        headers={"Content-Type": "application/json"},
        method="POST"
    )
    with urllib.request.urlopen(req) as res:
        print("Respon Drive:", res.read().decode("utf-8"))

if __name__ == "__main__":
    asyncio.run(buat_suara())
    render_video()
    upload_ke_drive()
