import io
import random
import zipfile
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont
import streamlit as st

st.set_page_config(page_title="3 Tweet Gösterici", layout="wide")

# --- GEÇİCİ KAPATMA (BAKIM MODU) ---
st.warning("Uygulama şu an geçici olarak kapalı. Birazdan tekrar dene.")
st.stop()

st.title("3 Tweet Gösterici")
st.info("5 çevirme hakkın var. Fazlası için wpden yaz bana.")

DEFAULT_TXT = Path("tweetler.txt")
FONT_PATH = Path("sfu7.ttf")
BATCH_SIZE = 3
MAX_SPINS = 5
MAX_GENERATES = 3
IMAGE_PICK_COUNT = 3
TARGET_W, TARGET_H = 1024, 1280
TARGET_SIZE = (TARGET_W, TARGET_H)

TEXT_X = 56
TEXT_Y = 590
LINE_HEIGHT = 83
DARK_TEXT = (45, 49, 52)
LIGHT_TEXT = (245, 245, 245)
DEFAULT_BLUE_BG = (26, 35, 43)

BG_OPTIONS = ["Beyaz", "Mavi", "Siyah"]


def load_tweets(uploaded_file) -> list[str]:
    if uploaded_file is not None:
        lines = uploaded_file.getvalue().decode("utf-8", errors="ignore").splitlines()
    elif DEFAULT_TXT.exists():
        lines = DEFAULT_TXT.read_text(encoding="utf-8", errors="ignore").splitlines()
    else:
        return []
    return [line.strip() for line in lines if line.strip()]


def wrap_dynamic(text: str, font: ImageFont.ImageFont, max_w: int) -> list[str]:
    lines = []
    words = text.split()
    current = ""
    for word in words:
        test = f"{current} {word}".strip()
        if font.getbbox(test)[2] <= max_w:
            current = test
        else:
            if current:
                lines.append(current)
            current = word
    if current:
        lines.append(current)
    return lines or [text]


def sample_template_blue_bg(rgb_img: Image.Image) -> tuple[int, int, int]:
    w, h = rgb_img.size
    samples = []
    coords = [
        (2, 2),
        (w - 3, 2),
        (2, h - 3),
        (w - 3, h - 3),
        (w // 2, h - 3),
    ]
    for sx, sy in coords:
        if 0 <= sx < w and 0 <= sy < h:
            px = rgb_img.getpixel((sx, sy))
            if isinstance(px, tuple) and len(px) >= 3:
                samples.append(px[:3])
    if not samples:
        return DEFAULT_BLUE_BG
    r = sum(p[0] for p in samples) // len(samples)
    g = sum(p[1] for p in samples) // len(samples)
    b = sum(p[2] for p in samples) // len(samples)
    if (r + g + b) / 3 > 170:
        return DEFAULT_BLUE_BG
    return (r, g, b)


def transform_template_image(photo_bytes: bytes, bg_theme: str = "Beyaz") -> tuple[Image.Image, bytes]:
    raw = Image.open(io.BytesIO(photo_bytes))
    icc = raw.info.get("icc_profile")

    img = raw.convert("RGB") if raw.mode != "RGB" else raw.copy()
    orig_w, orig_h = img.size
    ratio = min(TARGET_W / max(1, orig_w), TARGET_H / max(1, orig_h))
    new_w = max(1, int(orig_w * ratio))
    new_h = max(1, int(orig_h * ratio))

    img_resized = img.resize((new_w, new_h), Image.Resampling.LANCZOS)

    left = 1 if new_w > 4 else 0
    top = 1 if new_h > 8 else 0
    right = new_w - 1 if new_w > 4 else new_w
    bottom = new_h - 4 if new_h > 8 else new_h
    img_resized = img_resized.crop((left, top, right, bottom))

    if bg_theme == "Siyah":
        bg_color = (0, 0, 0)
    elif bg_theme == "Mavi":
        bg_color = sample_template_blue_bg(img_resized)
    else:
        bg_color = (255, 255, 255)

    background = Image.new("RGB", (TARGET_W, TARGET_H), bg_color)

    new_w, new_h = img_resized.size
    offset = ((TARGET_W - new_w) // 2, (TARGET_H - new_h) // 2)
    background.paste(img_resized, offset)

    out_io = io.BytesIO()
    save_kwargs = {
        "format": "JPEG",
        "quality": 100,
        "subsampling": 0,
    }
    if isinstance(icc, (bytes, bytearray)) and len(icc) > 0:
        save_kwargs["icc_profile"] = bytes(icc)

    try:
        background.save(out_io, **save_kwargs)
    except Exception:
        out_io = io.BytesIO()
        background.save(out_io, format="JPEG", quality=100, subsampling=0)

    jpg_bytes = out_io.getvalue()
    prepared_img = Image.open(io.BytesIO(jpg_bytes)).convert("RGB")
    return prepared_img, jpg_bytes


def generate_tweet_jpg(tweet_text: str, base_template: Image.Image, bg_theme: str = "Beyaz") -> bytes:
    img = base_template.copy()
    w, _ = img.size
    max_text_width = int(w * 0.85)
    font = ImageFont.truetype(str(FONT_PATH), 57) if FONT_PATH.exists() else ImageFont.load_default()
    lines = wrap_dynamic(tweet_text, font, max_text_width)

    text_color = DARK_TEXT if bg_theme == "Beyaz" else LIGHT_TEXT

    draw = ImageDraw.Draw(img)
    x, y = TEXT_X, TEXT_Y
    for line in lines:
        draw.text((x, y), line, fill=text_color, font=font)
        y += LINE_HEIGHT

    out = io.BytesIO()
    img.save(out, format="JPEG", quality=100, subsampling=0)
    return out.getvalue()


def build_zip(images: list[tuple[str, bytes]]) -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        for filename, data in images:
            zf.writestr(filename, data)
    return buf.getvalue()


st.session_state.setdefault("used_tweets", set())
st.session_state.setdefault("current_batch", [])
st.session_state.setdefault("batch_counter", 0)
st.session_state.setdefault("generate_counter", 0)
st.session_state.setdefault("show_upload", False)
st.session_state.setdefault("raw_template_bytes", None)
st.session_state.setdefault("custom_template_bytes", None)
st.session_state.setdefault("custom_template_size", None)
st.session_state.setdefault("generated_images", [])
st.session_state.setdefault("bg_theme", "Beyaz")

with st.sidebar:
    uploaded = st.file_uploader("İsteğe bağlı başka tweetler.txt yükle", type=["txt"])
    avoid_repeats = st.checkbox("Tekrar düşmesin (havuz bitince sıfırla)", value=True)
    if st.button("Geçmişi Sıfırla"):
        st.session_state.used_tweets.clear()
        st.session_state.current_batch = []
        st.session_state.batch_counter = 0
        st.session_state.generate_counter = 0
        st.session_state.show_upload = False
        st.session_state.raw_template_bytes = None
        st.session_state.custom_template_bytes = None
        st.session_state.custom_template_size = None
        st.session_state.generated_images = []
        st.session_state.bg_theme = "Beyaz"
        st.rerun()

tweets = load_tweets(uploaded)
if not tweets:
    st.warning("`tweetler.txt` bulunamadı veya boş.")
    st.stop()

remaining_spins = max(0, MAX_SPINS - st.session_state.batch_counter)
remaining_generates = max(0, MAX_GENERATES - st.session_state.generate_counter)

col_a, col_b, col_c, col_d = st.columns(4)
col_a.metric("Toplam Satır", len(tweets))
col_b.metric("Kalan Çevirme", remaining_spins)
col_c.metric("Kalan Üretme", remaining_generates)
col_d.metric("Tur Sayısı", st.session_state.batch_counter)

btn_col1, btn_col2, btn_col3 = st.columns([1, 1, 1])

with btn_col1:
    if remaining_spins > 0:
        if st.button("3 Tweet Göster", type="primary", use_container_width=True):
            if avoid_repeats:
                available = [t for t in tweets if t not in st.session_state.used_tweets]
                if not available:
                    st.session_state.used_tweets.clear()
                    available = list(tweets)
                    st.info("Tüm tweetler gösterildi, havuz sıfırlandı.")
            else:
                available = list(tweets)

            batch = random.sample(available, k=min(BATCH_SIZE, len(available)))
            st.session_state.current_batch = batch
            st.session_state.batch_counter += 1
            st.session_state.generated_images = []
            if avoid_repeats:
                st.session_state.used_tweets.update(batch)
            st.rerun()
    else:
        st.button("3 Tweet Göster", type="primary", disabled=True, use_container_width=True)
        st.warning("5 çevirme hakkın doldu. Fazlası için wpden yaz bana.")

with btn_col2:
    if st.button("Şablon Yükle", use_container_width=True):
        st.session_state.show_upload = True

with btn_col3:
    generate_clicked = st.button(
        "Üret",
        type="primary",
        disabled=(remaining_generates <= 0),
        use_container_width=True,
    )

if remaining_generates <= 0:
    st.warning("3 üretme hakkın doldu. Fazlası için wpden yaz bana.")

if st.session_state.show_upload:
    st.caption("Küçük profil başlığı veya görsel yükle; otomatik 1024×1280 tuvale ortalanıp kırpılır.")
    bg_theme = st.radio(
        "Arka plan rengi",
        BG_OPTIONS,
        horizontal=True,
        key="bg_theme",
    )
    tpl_file = st.file_uploader("Şablon görseli seç", type=["jpg", "jpeg", "png"], key="tpl_uploader")
    if tpl_file is not None:
        raw_bytes = tpl_file.getvalue()
        orig_size = Image.open(io.BytesIO(raw_bytes)).size
        _, transformed_bytes = transform_template_image(raw_bytes, bg_theme=bg_theme)
        st.session_state.raw_template_bytes = raw_bytes
        st.session_state.custom_template_bytes = transformed_bytes
        st.session_state.custom_template_size = orig_size
    elif st.session_state.raw_template_bytes is not None:
        orig_size = st.session_state.custom_template_size or TARGET_SIZE
        _, transformed_bytes = transform_template_image(
            st.session_state.raw_template_bytes,
            bg_theme=bg_theme,
        )
        st.session_state.custom_template_bytes = transformed_bytes

    if st.session_state.custom_template_bytes is not None:
        orig_size = st.session_state.custom_template_size or TARGET_SIZE
        st.image(
            st.session_state.custom_template_bytes,
            caption=f"Hazırlanan şablon ({orig_size[0]}×{orig_size[1]} → 1024×1280 · {bg_theme})",
            width=300,
        )

batch = st.session_state.current_batch

if generate_clicked:
    if remaining_generates <= 0:
        st.warning("3 üretme hakkın doldu. Fazlası için wpden yaz bana.")
    elif not batch:
        st.warning("Önce **3 Tweet Göster** ile tweet çek.")
    elif st.session_state.custom_template_bytes is None:
        st.warning("Önce **Şablon Yükle** tuşundan şablon yükle.")
    else:
        theme = st.session_state.bg_theme
        base_template = Image.open(io.BytesIO(st.session_state.custom_template_bytes)).convert("RGB")
        picked = batch[:IMAGE_PICK_COUNT]
        rendered = []
        run_no = st.session_state.generate_counter + 1
        for idx, tweet_text in enumerate(picked, start=1):
            jpg_bytes = generate_tweet_jpg(tweet_text, base_template, bg_theme=theme)
            rendered.append((f"uret_{run_no}_tweet_{idx}.jpg", jpg_bytes, tweet_text))
        st.session_state.generated_images = rendered
        st.session_state.generate_counter += 1
        st.rerun()

if st.session_state.generated_images:
    st.divider()
    st.subheader(f"Hazırlanan {len(st.session_state.generated_images)} JPG")
    zip_bytes = build_zip([(name, data) for name, data, _ in st.session_state.generated_images])
    st.download_button(
        "3 JPG'yi ZIP Olarak İndir",
        data=zip_bytes,
        file_name=f"tweet_3lu_{st.session_state.generate_counter}.zip",
        mime="application/zip",
    )
    cols = st.columns(3)
    for i, (filename, jpg_bytes, tweet_text) in enumerate(st.session_state.generated_images):
        with cols[i % 3]:
            st.image(jpg_bytes, caption=tweet_text[:55], use_container_width=True)
            st.download_button(
                f"{filename} İndir",
                data=jpg_bytes,
                file_name=filename,
                mime="image/jpeg",
                key=f"dl_{st.session_state.generate_counter}_{filename}",
            )

if batch:
    st.divider()
    st.subheader(f"Gösterilen Tweetler ({len(batch)} adet)")
    st.download_button(
        "Bu 3 Tweeti .txt Olarak İndir",
        data="\n".join(batch).encode("utf-8"),
        file_name="3_tweet.txt",
        mime="text/plain",
    )
    for i, tweet in enumerate(batch, start=1):
        st.write(f"**{i}.** {tweet}")
