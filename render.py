import asyncio
import base64
import json
import os
import subprocess
import urllib.parse
import urllib.request
import edge_tts

payload = json.loads(os.environ.get("CONTENT_PAYLOAD", "{}"))
row_id = payload.get("id", "PRD-TEST")
nama_produk = payload.get("nama_produk", "")
hook = payload.get("hook", "Cek produk keren ini!")
skrip = payload.get("skrip", "Ini adalah video uji coba otomatis.")
cta = "Cek link di bio / deskripsi!"

audio_file = "voice.mp3"
output_video = f"{row_id}.mp4"
upload_url = os.environ.get("GAS_UPLOAD_URL", "")
shopee_aff_id = os.environ.get("SHOPEE_AFFILIATE_ID", "")

# Buat link pencarian produk Shopee dengan parameter Affiliate ID
link_affiliate = ""
if shopee_aff_id and nama_produk:
    query = urllib.parse.quote(nama_produk)
    link_affiliate = f"https://shopee.co.id/search?keyword={query}&af_id={shopee_aff_id}"

async def buat_suara():
    voice = "id-ID-GadisNeural"
    communicate = edge_tts.Communicate(skrip, voice)
    await communicate.save(audio_file)

def render_video():
    teks_aman = hook.replace("'", "").replace(":", "").replace("\n", " ")[:60]
    cta_aman = cta.replace("'", "").replace(":", "")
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
        "-c:v", "libx264", "-tune", "stillimage",
        "-c:a", "aac", "-b:a", "192k",
        "-pix_fmt", "yuv420p", "-shortest",
        output_video
    ]
    subprocess.run(cmd, check=True)
    print(f"Video selesai dibuat: {output_video}")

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
