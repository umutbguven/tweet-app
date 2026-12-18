import random
from pathlib import Path
import streamlit as st

st.set_page_config(page_title="20 Tweet Gösterici", layout="wide")
st.title("20 Tweet Gösterici")
st.info("5 çevirme hakkın var. Fazlası için wpden yaz bana.")

DEFAULT_TXT = Path("tweetler.txt")
BATCH_SIZE = 20
MAX_SPINS = 5


def load_tweets(uploaded_file) -> list[str]:
    if uploaded_file is not None:
        lines = uploaded_file.getvalue().decode("utf-8", errors="ignore").splitlines()
    elif DEFAULT_TXT.exists():
        lines = DEFAULT_TXT.read_text(encoding="utf-8", errors="ignore").splitlines()
    else:
        return []
    return [line.strip() for line in lines if line.strip()]


st.session_state.setdefault("used_tweets", set())
st.session_state.setdefault("current_batch", [])
st.session_state.setdefault("batch_counter", 0)

with st.sidebar:
    uploaded = st.file_uploader("İsteğe bağlı başka tweetler.txt yükle", type=["txt"])
    avoid_repeats = st.checkbox("Tekrar düşmesin (havuz bitince sıfırla)", value=True)
    if st.button("Geçmişi Sıfırla"):
        st.session_state.used_tweets.clear()
        st.session_state.current_batch = []
        st.session_state.batch_counter = 0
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

if remaining > 0:
    if st.button("20 Tweet Göster", type="primary"):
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
        if avoid_repeats:
            st.session_state.used_tweets.update(batch)
        st.rerun()
else:
    st.button("20 Tweet Göster", type="primary", disabled=True)
    st.warning("5 çevirme hakkın doldu. Fazlası için wpden yaz bana.")

batch = st.session_state.current_batch
if batch:
    st.subheader(f"Gösterilen Tweetler ({len(batch)} adet)")
    st.download_button(
        "Bu 20 Tweeti .txt Olarak İndir",
        data="\n".join(batch).encode("utf-8"),
        file_name="20_tweet.txt",
        mime="text/plain",
    )
    for i, tweet in enumerate(batch, start=1):
        st.write(f"**{i}.** {tweet}")
