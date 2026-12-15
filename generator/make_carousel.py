"""Generates daily Instagram Carousel or Static Image posts for @nityagita.

Supports AI background generation via:
  - REPLICATE_API_TOKEN (Flux Schnell, ~$0.003/image)
  - GEMINI_API_KEY (Imagen 3)
Falls back to a rich procedural gradient if no API key is set.

Usage:
  python3 generator/make_carousel.py --out work/post --mode carousel
  python3 generator/make_carousel.py --out work/post --mode static
"""
import argparse
import base64
import json
import os
import random
import textwrap
import time
import urllib.request
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

WIDTH, HEIGHT = 1080, 1350  # 4:5 Instagram portrait

TOPICS = [
    {
        "hook": "Can Krishna understand you without words?",
        "verse_ref": "Bhagavad Gita 9.22",
        "sanskrit": "अनन्याश्चिन्तयन्तो मां ये जनाः पर्युपासते।",
        "meaning": "To those who worship Me alone with steady devotion, I personally carry what they lack and preserve what they have.",
        "takeaway": "You don't need perfect prayers. Sincere remembrance is enough — Krishna already knows what your heart carries.",
        "art_prompt": "Devotional digital painting of Lord Krishna playing flute under a warm golden sky, serene expression, glowing aura, clean composition, no text",
        "bg": (232, 176, 48),  # warm mustard
    },
    {
        "hook": "When dharma is at stake, silence is not peace.",
        "verse_ref": "Bhagavad Gita 2.31",
        "sanskrit": "स्वधर्ममपि चावेक्ष्य न विकम्पितुमर्हसि।",
        "meaning": "Considering your own duty (dharma), you should not waver. For a warrior, there is nothing nobler than a righteous struggle.",
        "takeaway": "Stand up for what is right, even when it feels uncomfortable. Courage in duty is true devotion.",
        "art_prompt": "Dramatic silhouette of Arjuna and Lord Krishna on a golden chariot at Kurukshetra sunset, smoky amber sky, epic spiritual art, no text",
        "bg": (28, 22, 18),  # dark amber
    },
    {
        "hook": "Overthinking the outcome? Read this.",
        "verse_ref": "Bhagavad Gita 2.47",
        "sanskrit": "कर्मण्येवाधिकारस्ते मा फलेषु कदाचन।",
        "meaning": "You have a right to perform your prescribed duties, but you are not entitled to the fruits of your actions.",
        "takeaway": "Give 100% to the effort today, and release the anxiety of tomorrow's result.",
        "art_prompt": "Minimalist spiritual illustration of Lord Krishna with calm blue aura and lotus, soft sky blue background, serene, no text",
        "bg": (45, 115, 190),  # bright sky blue
    },
]


def load_font(size, bold=False):
    candidates = [
        "/System/Library/Fonts/Supplemental/Arial Bold.ttf" if bold else "/System/Library/Fonts/Supplemental/Arial.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf" if bold else "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
    ]
    for path in candidates:
        if os.path.exists(path):
            return ImageFont.truetype(path, size)
    return ImageFont.load_default()


def generate_ai_image(prompt, out_path):
    """Try Replicate Flux Schnell, then Gemini Imagen, else return False."""
    rep_token = os.environ.get("REPLICATE_API_TOKEN")
    if rep_token:
        req = urllib.request.Request(
            "https://api.replicate.com/v1/models/black-forest-labs/flux-schnell/predictions",
            data=json.dumps({"input": {"prompt": prompt, "aspect_ratio": "4:5"}}).encode(),
            headers={"Authorization": f"Bearer {rep_token}", "Content-Type": "application/json"},
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=60) as r:
            pred = json.load(r)
        poll_url = pred["urls"]["get"]
        for _ in range(30):
            time.sleep(2)
            pr = urllib.request.Request(poll_url, headers={"Authorization": f"Bearer {rep_token}"})
            with urllib.request.urlopen(pr, timeout=30) as r:
                res = json.load(r)
            if res["status"] == "succeeded":
                img_url = res["output"][0] if isinstance(res["output"], list) else res["output"]
                urllib.request.urlretrieve(img_url, out_path)
                return True
            if res["status"] in ("failed", "canceled"):
                break

    gem_key = os.environ.get("GEMINI_API_KEY")
    if gem_key:
        url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-2.5-flash-image:generateContent?key={gem_key}"
        payload = {
            "contents": [{"parts": [{"text": prompt}]}],
            "generationConfig": {"responseModalities": ["IMAGE"]},
        }
        req = urllib.request.Request(url, data=json.dumps(payload).encode(),
                                     headers={"Content-Type": "application/json"}, method="POST")
        with urllib.request.urlopen(req, timeout=60) as r:
            res = json.load(r)
        for part in res["candidates"][0]["content"]["parts"]:
            if "inlineData" in part:
                Path(out_path).write_bytes(base64.b64decode(part["inlineData"]["data"]))
                return True

    return False


def make_gradient(bg_rgb):
    img = Image.new("RGB", (WIDTH, HEIGHT), bg_rgb)
    draw = ImageDraw.Draw(img)
    r, g, b = bg_rgb
    for y in range(HEIGHT):
        factor = 0.65 + 0.35 * (y / HEIGHT)
        draw.line([(0, y), (WIDTH, y)], fill=(int(r * factor), int(g * factor), int(b * factor)))
    return img


def draw_centered_text(draw, text, y_start, font, fill=(255, 255, 255), max_chars=24, line_spacing=18):
    lines = textwrap.wrap(text, width=max_chars)
    y = y_start
    for line in lines:
        bbox = draw.textbbox((0, 0), line, font=font)
        w = bbox[2] - bbox[0]
        h = bbox[3] - bbox[1]
        draw.text(((WIDTH - w) // 2, y), line, font=font, fill=fill)
        y += h + line_spacing
    return y


def add_watermark(draw):
    font = load_font(30, bold=True)
    text = "| @nityagita"
    bbox = draw.textbbox((0, 0), text, font=font)
    w = bbox[2] - bbox[0]
    draw.text(((WIDTH - w) // 2, HEIGHT - 75), text, font=font, fill=(255, 255, 255))


def render_carousel(topic, art_path, out_dir):
    slides = []
    # Slide 1: Hook + AI Art
    if art_path and os.path.exists(art_path):
        s1 = Image.open(art_path).convert("RGB").resize((WIDTH, HEIGHT))
        overlay = Image.new("RGBA", (WIDTH, HEIGHT), (0, 0, 0, 110))
        s1 = Image.alpha_composite(s1.convert("RGBA"), overlay).convert("RGB")
    else:
        s1 = make_gradient(topic["bg"])
    d1 = ImageDraw.Draw(s1)
    draw_centered_text(d1, topic["hook"], 160, load_font(64, bold=True), max_chars=20)
    draw_centered_text(d1, "Swipe →", HEIGHT - 160, load_font(36, bold=True), fill=(255, 220, 120))
    add_watermark(d1)
    p1 = out_dir / "slide_1.jpg"
    s1.save(p1, quality=92)
    slides.append(str(p1))

    # Slide 2: Verse Meaning
    s2 = make_gradient(topic["bg"])
    d2 = ImageDraw.Draw(s2)
    draw_centered_text(d2, topic["verse_ref"], 220, load_font(42, bold=True), fill=(255, 230, 150))
    draw_centered_text(d2, f'"{topic["meaning"]}"', 380, load_font(48, bold=False), max_chars=26)
    add_watermark(d2)
    p2 = out_dir / "slide_2.jpg"
    s2.save(p2, quality=92)
    slides.append(str(p2))

    # Slide 3: Takeaway + App CTA
    s3 = make_gradient(topic["bg"])
    d3 = ImageDraw.Draw(s3)
    draw_centered_text(d3, topic["takeaway"], 320, load_font(50, bold=True), max_chars=24)
    draw_centered_text(d3, "Read full shloka & audio on NityaGita App\n(Link in Bio)", 820,
                       load_font(36, bold=True), fill=(255, 230, 150), max_chars=30)
    add_watermark(d3)
    p3 = out_dir / "slide_3.jpg"
    s3.save(p3, quality=92)
    slides.append(str(p3))
    return slides


def render_static(topic, art_path, out_dir):
    if art_path and os.path.exists(art_path):
        img = Image.open(art_path).convert("RGB").resize((WIDTH, HEIGHT))
        overlay = Image.new("RGBA", (WIDTH, HEIGHT), (0, 0, 0, 120))
        img = Image.alpha_composite(img.convert("RGBA"), overlay).convert("RGB")
    else:
        img = make_gradient(topic["bg"])
    d = ImageDraw.Draw(img)
    draw_centered_text(d, topic["hook"], 380, load_font(62, bold=True), max_chars=22)
    draw_centered_text(d, f"— {topic['verse_ref']}", 760, load_font(38, bold=True), fill=(255, 220, 120))
    add_watermark(d)
    p = out_dir / "static_1.jpg"
    img.save(p, quality=92)
    return [str(p)]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    ap.add_argument("--mode", choices=["carousel", "static"], default="carousel")
    ap.add_argument("--index", type=int, default=-1)
    args = ap.parse_args()

    out_dir = Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)
    topic = TOPICS[args.index % len(TOPICS)] if args.index >= 0 else random.choice(TOPICS)

    art_path = out_dir / "art.png"
    has_art = generate_ai_image(topic["art_prompt"], str(art_path))

    files = render_carousel(topic, str(art_path) if has_art else None, out_dir) if args.mode == "carousel" \
        else render_static(topic, str(art_path) if has_art else None, out_dir)

    caption = (
        f"{topic['hook']}\n\n"
        f"{topic['sanskrit']}\n\n"
        f"{topic['meaning']}\n\n"
        f"📲 Read daily shlokas & meaning on the NityaGita app — link in bio.\n\n"
        f"#BhagavadGita #KrishnaWisdom #NityaGita #LordKrishna #SanatanDharma #GitaQuotes"
    )
    (out_dir / "meta.json").write_text(json.dumps({
        "mode": args.mode,
        "verse_ref": topic["verse_ref"],
        "files": files,
        "instagram_caption": caption,
    }, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Generated {args.mode} ({len(files)} image(s)) in {out_dir}")


if __name__ == "__main__":
    main()
