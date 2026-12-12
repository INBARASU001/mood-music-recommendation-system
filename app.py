import re
import html
import pandas as pd
import requests
import streamlit as st
import streamlit.components.v1 as components

st.set_page_config(page_title="MoodTunes", page_icon="🎵", layout="wide")

st.markdown("""
<style>
.stApp { background: linear-gradient(180deg, #0f0f1a 0%, #121212 60%); }
#MainMenu, footer { visibility: hidden; }
section[data-testid="stSidebar"] { background: #0b0b0b; }

.hero h1 { font-size: 46px; font-weight: 800; color: #1DB954; margin: 0; }
.hero p { color: #b3b3b3; font-size: 17px; margin: 4px 0 20px; }

.now { background: linear-gradient(135deg, #1DB954, #116530);
       padding: 18px; border-radius: 16px; margin-bottom: 12px; }
.now h3 { margin: 0; color: white; font-size: 22px; }
.now p { margin: 2px 0 0; color: #e8ffe8; }

div.stButton > button { width: 100%; justify-content: flex-start; background: #181818;
       color: white; border: 1px solid #2a2a2a; border-radius: 12px; padding: 10px 14px; }
div.stButton > button:hover { border-color: #1DB954; color: #1DB954; background: #202020; }
</style>
""", unsafe_allow_html=True)


@st.cache_data
def load_songs():
    df = pd.read_csv("languages.csv")
    df.columns = [c.strip().lower() for c in df.columns]
    df = df.rename(columns={"artist_name": "artists", "artist": "artists"})
    return df


songs = load_songs()

need = ["track_id", "track_name", "artists", "valence", "energy", "language"]
missing = [c for c in need if c not in songs.columns]
if missing:
    st.error("These columns are missing in languages.csv: " + ", ".join(missing))
    st.stop()

songs = songs.dropna(subset=need)
songs = songs.drop_duplicates(subset=["track_name", "artists"])
if "year" in songs.columns:
    songs["year"] = pd.to_numeric(songs["year"], errors="coerce")

all_languages = sorted(songs["language"].unique())

QUEUE = 5

moods = {
    "happy": (0.9, 0.8),
    "sad": (0.1, 0.2),
    "calm": (0.6, 0.2),
    "angry": (0.2, 0.9),
    "workout": (0.5, 0.95),
    "romantic": (0.7, 0.4),
    "party": (0.85, 0.9),
    "focus": (0.4, 0.3),
    "heartbreak": (0.15, 0.4),
    "chill": (0.65, 0.45),
    "motivated": (0.7, 0.85),
    "nostalgic": (0.5, 0.35),
    "peaceful": (0.5, 0.1),
    "sleepy": (0.3, 0.1),
    "roadtrip": (0.7, 0.7),
    "rainy": (0.35, 0.3),
    "swag": (0.6, 0.8),
    "emotional": (0.2, 0.5),
    "dance": (0.8, 0.95),
    "morning": (0.75, 0.5),
    "mass": (0.55, 0.9),
}

keywords = {
    "happy": ["happy", "santhosham", "great", "excited", "good day"],
    "sad": ["sad", "cry", "alone", "kashtam", "tired"],
    "calm": ["calm", "peace", "quiet", "amaidhi"],
    "angry": ["angry", "kovam", "mad", "irritated", "hate"],
    "workout": ["gym", "workout", "run", "exercise"],
    "romantic": ["love", "crush", "kadhal", "romantic"],
    "party": ["party", "celebrate", "fun", "friends"],
    "focus": ["study", "focus", "exam", "reading"],
    "heartbreak": ["breakup", "broke up", "miss", "dumped"],
    "chill": ["chill", "vibe", "relax", "relaxed"],
    "motivated": ["motivate", "motivated", "goal", "success"],
    "nostalgic": ["nostalgia", "nostalgic", "old songs", "school days", "memories"],
    "peaceful": ["peaceful", "meditation", "yoga", "prayer"],
    "sleepy": ["sleep", "sleepy", "bed", "thookam"],
    "roadtrip": ["trip", "travel", "drive", "ride", "long drive"],
    "rainy": ["rain", "rainy", "mazhai", "cloudy"],
    "swag": ["swag", "style", "cool", "attitude"],
    "emotional": ["emotional", "feeling", "hurt", "tears"],
    "dance": ["dance", "dj", "club", "kuthu"],
    "morning": ["morning", "wake", "sunrise", "fresh"],
    "mass": ["mass", "massu", "thalaiva", "hero"],
}


def detect(text):
    text = text.lower()
    scores = {}
    for m, words in keywords.items():
        scores[m] = sum(bool(re.search(r"\b" + w + r"\b", text)) for w in words)
    best = max(scores, key=scores.get)
    if scores[best] > 0:
        return best
    return None


def pick(df, valence, energy):
    df = df.copy()
    df["distance"] = abs(df["valence"] - valence) + abs(df["energy"] - energy)
    top = df.sort_values("distance").head(count * 3)
    return top.sample(min(count, len(top)))


@st.cache_data
def on_spotify(track_id):
    try:
        r = requests.get(
            "https://open.spotify.com/oembed",
            params={"url": "https://open.spotify.com/track/" + track_id},
            timeout=5,
        )
        return r.status_code == 200
    except Exception:
        return False


@st.cache_data
def find_video(name, artist):
    key = st.secrets.get("YOUTUBE_KEY")
    if not key:
        return None
    r = requests.get(
        "https://www.googleapis.com/youtube/v3/search",
        params={
            "part": "snippet",
            "q": name + " " + artist.split(";")[0] + " song",
            "type": "video",
            "videoEmbeddable": "true",
            "maxResults": 1,
            "key": key,
        },
    )
    items = r.json().get("items", [])
    if items:
        return items[0]["id"]["videoId"]
    return None


def youtube_player(first_id, next_ids):
    url = "https://www.youtube.com/embed/" + first_id + "?autoplay=1&rel=0"
    if next_ids:
        url += "&playlist=" + ",".join(next_ids)
    components.iframe(url, height=380)


# ---------- Header ----------
st.markdown(
    '<div class="hero"><h1>🎵 MoodTunes</h1><p>Tell us your mood, we\'ll pick the songs</p></div>',
    unsafe_allow_html=True,
)

if "history" not in st.session_state:
    st.session_state.history = []
if "favs" not in st.session_state:
    st.session_state.favs = {}

# ---------- Filters ----------
with st.container(border=True):
    c1, c2, c3, c4 = st.columns(4)
    mood = c1.selectbox("What's your mood?", list(moods.keys()))
    chosen = c2.multiselect(
        "Language (leave empty for all)",
        all_languages,
        default=[l for l in all_languages if l == "Tamil"],
    )
    if "year" in songs.columns:
        era = c3.selectbox("Release period", ["Any", "2020 and later", "2010 to 2019", "Before 2010"])
    else:
        era = "Any"
    count = c4.slider("How many songs?", 5, 30, 10)
    text = st.text_input("Or type how you feel (optional)")

detected = detect(text)
active = detected or mood
if detected:
    st.info("Detected mood: " + detected)

valence, energy = moods[active]

pool = songs
if chosen:
    pool = pool[pool["language"].isin(chosen)]
if era == "2020 and later":
    pool = pool[pool["year"] >= 2020]
elif era == "2010 to 2019":
    pool = pool[(pool["year"] >= 2010) & (pool["year"] < 2020)]
elif era == "Before 2010":
    pool = pool[pool["year"] < 2010]

st.caption(str(len(pool)) + " songs available")

settings = (active, tuple(chosen), era, count)

if st.button("Refresh 🔄") or st.session_state.get("settings") != settings:
    st.session_state.settings = settings
    if pool.empty:
        st.warning("No songs found for this combination. Try a different language, mood or period.")
    else:
        st.session_state.list = pick(pool, valence, energy)
        st.session_state.now = None

# ---------- Song search ----------
with st.expander("🔍 Song search (find similar songs)"):
    query = st.text_input("Type a song name")
    if query:
        found = songs[songs["track_name"].str.contains(query, case=False, na=False, regex=False)].head(10)
        if found.empty:
            st.warning("Song not found")
        else:
            labels = [r["track_name"] + " - " + r["artists"] for _, r in found.iterrows()]
            choice = st.selectbox("Which song?", labels)
            if st.button("Show similar songs"):
                row = found.iloc[labels.index(choice)]
                others = songs[songs["track_id"] != row["track_id"]]
                st.session_state.now = row
                st.session_state.history.append(choice)
                st.session_state.list = pick(others, row["valence"], row["energy"])
                st.rerun()

# ---------- Player + song list ----------
if "list" in st.session_state:
    left, right = st.columns(2, gap="large")

    with left:
        st.subheader("Now Playing 🎧")
        if st.session_state.now is None:
            st.info("Click a song on the right to play ▶")
        else:
            now = st.session_state.now
            st.markdown(
                '<div class="now"><h3>' + html.escape(now["track_name"]) + "</h3><p>"
                + html.escape(now["artists"]) + "</p></div>",
                unsafe_allow_html=True,
            )

            use_spotify = st.checkbox("Listen on Spotify", key="sp")
            video = find_video(now["track_name"], now["artists"])

            if video and not use_spotify:
                next_ids = []
                next_names = []
                for _, r in st.session_state.list.head(QUEUE).iterrows():
                    v = find_video(r["track_name"], r["artists"])
                    if v and v != video:
                        next_ids.append(v)
                        next_names.append(r["track_name"] + " - " + r["artists"])
                st.caption("Playing on YouTube ▶ (the next song plays automatically)")
                youtube_player(video, next_ids)
                if next_names:
                    st.write("**Up next ⏭**")
                    for n in next_names:
                        st.write("• " + n)
            elif on_spotify(now["track_id"]):
                st.caption("Available on Spotify ✅ (log in to Spotify to hear the full song)")
                components.iframe("https://open.spotify.com/embed/track/" + now["track_id"], height=152)
            else:
                st.warning("Video not found")

            if st.button("❤️ Add to favorites", key="addfav"):
                st.session_state.favs[now["track_id"]] = now.to_dict()
                st.toast("Added to favorites ❤️")

    with right:
        st.subheader("Click to play ▶")
        for i, row in st.session_state.list.iterrows():
            if st.button(row["track_name"] + " - " + row["artists"], key=str(i)):
                st.session_state.now = row
                st.session_state.history.append(row["track_name"] + " - " + row["artists"])
                others = pool[pool["track_id"] != row["track_id"]]
                st.session_state.list = pick(others, row["valence"], row["energy"])
                st.rerun()

# ---------- Sidebar ----------
st.sidebar.subheader("Favorites ❤️")
for tid, fav in list(st.session_state.favs.items()):
    if st.sidebar.button(fav["track_name"] + " - " + fav["artists"], key="fav" + tid):
        st.session_state.now = pd.Series(fav)
        st.rerun()

st.sidebar.subheader("History 🕘")
for h in reversed(st.session_state.history[-10:]):
    st.sidebar.write(h)
components.html(
    """
    <script>
    function hideBadge() {
        window.top.document.querySelectorAll('[href*="streamlit.io"]').forEach(function (e) {
            e.style.display = "none";
        });
    }
    hideBadge();
    setInterval(hideBadge, 1000);
    </script>
    """,
    height=0,
)
