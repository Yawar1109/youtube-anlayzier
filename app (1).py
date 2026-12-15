import re
import streamlit as st
from groq import Groq
from youtube_transcript_api import YouTubeTranscriptApi

MODEL = "llama-3.3-70b-versatile"   # free Groq model
MAX_CHARS = 24000                    # keep transcript within free-tier limits

st.set_page_config(page_title="YouTube Summarizer", page_icon="🎬")
st.title("🎬 YouTube Summarizer")

# ---------- Sidebar: configuration ----------
with st.sidebar:
    st.header("Configuration")
    api_key = st.text_input("Enter your Groq API key", type="password")
    st.caption("Get a free key at console.groq.com")


# ---------- Helpers ----------
def get_video_id(url):
    match = re.search(r"(?:v=|youtu\.be/|shorts/|embed/)([A-Za-z0-9_-]{11})", url)
    return match.group(1) if match else None


def fetch_transcript(url):
    video_id = get_video_id(url)
    if not video_id:
        raise ValueError("Could not find a video ID in that link.")
    try:  # newer versions of youtube-transcript-api
        data = YouTubeTranscriptApi().fetch(video_id)
        return " ".join(s.text for s in data)
    except AttributeError:  # older versions
        data = YouTubeTranscriptApi.get_transcript(video_id)
        return " ".join(s["text"] for s in data)


def ask_groq(client, messages):
    response = client.chat.completions.create(
        model=MODEL, messages=messages, temperature=0.3
    )
    return response.choices[0].message.content


def summarize(client, transcript):
    prompt = (
        "Summarize this video transcript in exactly three sections:\n"
        "## Overview\n(2-3 sentences)\n"
        "## Key Points\n(5-8 bullet points)\n"
        "## Conclusion\n(2-3 sentences)\n\n"
        f"Transcript:\n{transcript[:MAX_CHARS]}"
    )
    return ask_groq(client, [{"role": "user", "content": prompt}])


# ---------- Session state ----------
for key, default in [("transcript", ""), ("summary", ""), ("chat", [])]:
    if key not in st.session_state:
        st.session_state[key] = default

# ---------- Input ----------
tab_link, tab_paste = st.tabs(["YouTube link", "Paste transcript"])
with tab_link:
    url = st.text_input("YouTube URL")
with tab_paste:
    pasted = st.text_area("Paste transcript here", height=200)

if st.button("Summarize", type="primary"):
    if not api_key:
        st.error("Please enter your Groq API key in the sidebar.")
    else:
        try:
            with st.spinner("Working..."):
                if pasted.strip():
                    text = pasted.strip()
                elif url.strip():
                    text = fetch_transcript(url.strip())
                else:
                    st.warning("Give a link or paste a transcript.")
                    st.stop()
                client = Groq(api_key=api_key)
                st.session_state.transcript = text
                st.session_state.summary = summarize(client, text)
                st.session_state.chat = []
        except Exception as e:
            st.error(f"Something went wrong: {e}")
            st.info("If the link fails, copy the transcript from YouTube and paste it in the other tab.")

# ---------- Summary ----------
if st.session_state.summary:
    st.markdown(st.session_state.summary)
    st.divider()
    st.subheader("Ask follow-up questions")

    for msg in st.session_state.chat:
        with st.chat_message(msg["role"]):
            st.markdown(msg["content"])

    question = st.chat_input("Ask something about the video...")
    if question and api_key:
        st.session_state.chat.append({"role": "user", "content": question})
        system = {
            "role": "system",
            "content": "Answer using only this video transcript. "
                       "If the answer is not there, say so.\n\n"
                       + st.session_state.transcript[:MAX_CHARS],
        }
        try:
            client = Groq(api_key=api_key)
            answer = ask_groq(client, [system] + st.session_state.chat)
            st.session_state.chat.append({"role": "assistant", "content": answer})
        except Exception as e:
            st.error(f"Error: {e}")
        st.rerun()
