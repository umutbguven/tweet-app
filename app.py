import io
import random
import zipfile
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont
import streamlit as st

st.set_page_config(page_title="20 Tweet Gösterici", layout="wide")
st.title("20 Tweet Gösterici")
st.info("5 çevirme hakkın var. Fazlası için wpden yaz bana.")

DEFAULT_TXT = Path("tweetler.txt")
FONT_PATH = Path("sfu7.ttf")
BATCH_SIZE = 20
MAX_SPINS = 5
IMAGE_PICK_COUNT = 3
TARGET_SIZE = (1024, 1280)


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


def prepare_template(template_file) -> Image.Image:
    img = Image.open(template_file).convert("RGB")
    if img.size != TARGET_SIZE:
        img = img.resize(TARGET_SIZE, Image.Resampling.LANCZOS)
    return img


def generate_tweet_jpg(tweet_text: str, base_template: Image.Image) -> bytes:
    img = base_template.copy()
    w, _ = img.size
    max_text_width = int(w * 0.85)
    font = ImageFont.truetype(str(FONT_PATH), 57) if FONT_PATH.exists() else ImageFont.load_default()
    lines = wrap_dynamic(tweet_text, font, max_text_width)

    draw = ImageDraw.Draw(img)
    text_color = (45, 49, 52)
    x, y = 56, 590
    for line in lines:
        draw.text((x, y), line, fill=text_color, font=font)
        y += 83

    out = io.BytesIO()
    img.save(out, format="JPEG", quality=95, subsampling=0)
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
st.session_state.setdefault("show_upload", False)
st.session_state.setdefault("custom_template_bytes", None)
st.session_state.setdefault("custom_template_size", None)
st.session_state.setdefault("generated_images", [])

with st.sidebar:
    uploaded = st.file_uploader("İsteğe bağlı başka tweetler.txt yükle", type=["txt"])
    avoid_repeats = st.checkbox("Tekrar düşmesin (havuz bitince sıfırla)", value=True)
    if st.button("Geçmişi Sıfırla"):
        st.session_state.used_tweets.clear()
        st.session_state.current_batch = []
        st.session_state.batch_counter = 0
        st.session_state.show_upload = False
        st.session_state.custom_template_bytes = None
        st.session_state.custom_template_size = None
        st.session_state.generated_images = []
        st.rerun()

tweets = load_tweets(uploaded)
if not tweets:
    st.warning("`tweetler.txt` bulunamadı veya boş.")
    st.stop()

remaining = max(0, MAX_SPINS - st.session_state.batch_counter)

col_a, col_b, col_c = st.columns(3)
col_a.metric("Toplam Satır", len(tweets))
col_b.metric("Kalan Çevirme Hakkı", remaining)
col_c.metric("Tur Sayısı", st.session_state.batch_counter)

btn_col1, btn_col2, btn_col3 = st.columns([1, 1, 1])

with btn_col1:
    if remaining > 0:
        if st.button("20 Tweet Göster", type="primary", use_container_width=True):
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
        st.button("20 Tweet Göster", type="primary", disabled=True, use_container_width=True)
        st.warning("5 çevirme hakkın doldu. Fazlası için wpden yaz bana.")

with btn_col2:
    if st.button("Şablon Yükle", use_container_width=True):
        st.session_state.show_upload = True

with btn_col3:
    generate_clicked = st.button("Üret", type="primary", use_container_width=True)

if st.session_state.show_upload:
    st.caption("Önerilen şablon boyutu: 1024×1280 (JPG/PNG)")
    tpl_file = st.file_uploader("1024×1280 şablon seç", type=["jpg", "jpeg", "png"], key="tpl_uploader")
    if tpl_file is not None:
        raw_img = Image.open(tpl_file).convert("RGB")
        orig_size = raw_img.size
        resized_img = raw_img.resize(TARGET_SIZE, Image.Resampling.LANCZOS) if orig_size != TARGET_SIZE else raw_img
        buf = io.BytesIO()
        resized_img.save(buf, format="JPEG", quality=95, subsampling=0)
        st.session_state.custom_template_bytes = buf.getvalue()
        st.session_state.custom_template_size = orig_size
        if orig_size != TARGET_SIZE:
            st.info(f"Yüklenen şablon {orig_size[0]}×{orig_size[1]} idi, 1024×1280'e uyarlandı.")
        else:
            st.success("1024×1280 şablon hazır.")

batch = st.session_state.current_batch

if generate_clicked:
    if not batch:
        st.warning("Önce **20 Tweet Göster** ile tweet çek.")
    elif st.session_state.custom_template_bytes is None:
        st.warning("Önce **Şablon Yükle** tuşundan 1024×1280 şablon yükle.")
    else:
        base_template = Image.open(io.BytesIO(st.session_state.custom_template_bytes)).convert("RGB")
        picked = random.sample(batch, k=min(IMAGE_PICK_COUNT, len(batch)))
        rendered = []
        for idx, tweet_text in enumerate(picked, start=1):
            jpg_bytes = generate_tweet_jpg(tweet_text, base_template)
            rendered.append((f"tweet_{idx}.jpg", jpg_bytes, tweet_text))
        st.session_state.generated_images = rendered

if st.session_state.generated_images:
    st.divider()
    st.subheader("Hazırlanan 3 JPG")
    zip_bytes = build_zip([(name, data) for name, data, _ in st.session_state.generated_images])
    st.download_button(
        "3 JPG'yi ZIP Olarak İndir",
        data=zip_bytes,
        file_name="tweet_3lu.zip",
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
                key=f"dl_{filename}",
            )

if batch:
    st.divider()
    st.subheader(f"Gösterilen Tweetler ({len(batch)} adet)")
    st.download_button(
        "Bu 20 Tweeti .txt Olarak İndir",
        data="\n".join(batch).encode("utf-8"),
        file_name="20_tweet.txt",
        mime="text/plain",
    )
    for i, tweet in enumerate(batch, start=1):
        st.write(f"**{i}.** {tweet}")
