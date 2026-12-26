import asyncio
import json
import os
import subprocess
import sys
import edge_tts

# Ambil data yang dikirim dari Google Apps Script
payload = json.loads(os.environ.get("CONTENT_PAYLOAD", "{}"))
row_id = payload.get("id", "PRD-TEST")
hook = payload.get("hook", "Cek produk keren ini!")
skrip = payload.get("skrip", "Ini adalah video uji coba otomatis.")
cta = "Cek link di bio / deskripsi!"

audio_file = "voice.mp3"
output_video = f"{row_id}.mp4"

async def buat_suara():
    # Suara Indonesia ramah & natural
    voice = "id-ID-GadisNeural"
    communicate = edge_tts.Communicate(skrip, voice)
    await communicate.save(audio_file)

def render_video():
    # Bersihkan teks untuk FFmpeg drawtext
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

if __name__ == "__main__":
    asyncio.run(buat_suara())
    render_video()
  
