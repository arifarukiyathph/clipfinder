import logging
import os
import glob
import json
import shutil
import subprocess
import tempfile
import traceback

import streamlit as st
import whisper
from dotenv import load_dotenv
import google.generativeai as genai

# ── Logging ───────────────────────────────────────────────────────────────────
logging.basicConfig(
    level=logging.ERROR,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger("hook_detector")


class VideoFileError(Exception):
    """
    Raised when the problem is caused by the uploaded video itself
    (bad format, no audio, corrupt file, etc.).
    The exception message is shown directly to the user.
    """
    pass

# ── Bootstrap ────────────────────────────────────────────────────────────────
load_dotenv()

st.set_page_config(
    page_title="Clip Finder",
    page_icon=None,
    layout="wide",
)

# ── Global CSS ────────────────────────────────────────────────────────────────
st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@300;400;500;600;700&display=swap');
@import url('https://fonts.googleapis.com/css2?family=Archivo+Black&display=swap');

html, body, [class*="css"] {
    font-family: 'Inter', sans-serif;
}

/* ── Page background ── */
.stApp {
    background: #1c3f34;
    color: #e8d6cf;
}

/* ── Header area ── */
.app-header {
    padding: 2.5rem 0 1.5rem;
    text-align: center;
}
.app-header h1 {
    font-family: 'Archivo Black', sans-serif;
    font-size: 2rem;
    font-weight: 400;
    color: #e8d6cf;
    letter-spacing: 2px;
    -webkit-text-fill-color: #e8d6cf;
    text-transform: uppercase;
    margin: 0 0 0.35rem;
}
.app-header p {
    color: rgba(232, 214, 207, 0.55);
    font-size: 1rem;
    letter-spacing: 0.12em;
    text-transform: uppercase;
    margin: 0;
}

/* ── Control card ── */
.control-card {
    background: #152e26;
    border: 1px solid #254d41;
    border-radius: 14px;
    padding: 1.6rem 1.8rem;
}

/* ── Hook card ── */
.hook-card {
    background: #152e26;
    border: 1px solid #254d41;
    border-radius: 14px;
    padding: 1.2rem 1.4rem;
    margin-bottom: 1.2rem;
    transition: border-color 0.2s;
}
.hook-card:hover {
    border-color: #e8d6cf;
}
/* Hide the auto-closed empty div.hook-card that the browser generates from
   the bare opening st.markdown('<div class="hook-card">') call */
.hook-card:empty {
    display: none;
}
.hook-meta {
    display: flex;
    align-items: center;
    gap: 0.75rem;
    margin-bottom: 0.8rem;
    flex-wrap: wrap;
}
.hook-badge {
    background: linear-gradient(135deg, #4a7c68 0%, #2e5c4a 100%);
    color: #e8d6cf;
    font-size: 0.72rem;
    font-weight: 700;
    text-transform: uppercase;
    letter-spacing: 0.08em;
    padding: 0.2rem 0.65rem;
    border-radius: 20px;
}
.hook-ts {
    color: #9ecfba;
    font-size: 0.82rem;
    font-weight: 500;
    font-variant-numeric: tabular-nums;
}
.hook-desc {
    color: #e8d6cf;
    font-size: 0.9rem;
    line-height: 1.55;
    margin: 0;
}
.hook-snippet {
    color: rgba(232, 214, 207, 0.55);
    font-size: 0.8rem;
    font-style: italic;
    margin-top: 0.55rem;
    border-left: 2px solid #254d41;
    padding-left: 0.75rem;
}

/* ── Section header ── */
.section-title {
    font-size: 1.05rem;
    font-weight: 600;
    color: #e8d6cf;
    margin: 0 0 1rem;
}

/* ── Keyword section ── */
.keyword-section {
    background: #152e26;
    border: 1px solid #254d41;
    border-radius: 14px;
    padding: 1.2rem 1.4rem;
    margin-top: 2rem;
}

/* ── No-hooks state ── */
.empty-state {
    text-align: center;
    padding: 3rem 1rem;
    color: rgba(232, 214, 207, 0.55);
    font-size: 0.92rem;
}
.empty-state .icon {
    font-size: 2.5rem;
    margin-bottom: 0.75rem;
}

/* ── Divider ── */
hr {
    border: none;
    border-top: 1px solid #254d41;
    margin: 2rem 0;
}

/* ── Override Streamlit video element ── */
video {
    border-radius: 10px;
}

/* ── Streamlit button tweak ── */
.stButton > button {
    border-radius: 10px;
    font-weight: 600;
    letter-spacing: 0.02em;
    background-color: #b26118 !important;
    border-color: #b26118 !important;
    color: #f5e6d0 !important;
}
.stButton > button:hover {
    background-color: #8c4a10 !important;
    border-color: #8c4a10 !important;
}
.stButton > button:active {
    background-color: #6e3a0d !important;
    border-color: #6e3a0d !important;
}

/* ── Selectbox inner control — match file uploader exactly ── */
[data-testid="stSelectbox"] > div > div {
    background: #0f2219 !important;
    border: 1px solid #254d41 !important;
    border-radius: 8px !important;
    padding: 0.45rem 0.85rem !important;
    min-height: 56px !important;
    display: flex !important;
    align-items: center !important;
}

/* ── Match file uploader + selectbox height & style ── */

/* Give the uploader the same rounded-box look as the selectbox */
[data-testid="stFileUploader"] section {
    background: #0f2219 !important;
    border: 1px solid #254d41 !important;
    border-radius: 8px !important;
    padding: 0.45rem 0.85rem !important;
    min-height: 2.6rem !important;
    display: flex !important;
    align-items: center !important;
}
[data-testid="stFileUploader"] section > div {
    display: flex;
    align-items: center;
    gap: 0.65rem;
    width: 100%;
}
/* Shrink the upload icon to inline size */
[data-testid="stFileUploader"] section svg {
    width: 1.1rem;
    height: 1.1rem;
    flex-shrink: 0;
}
/* Hide the "Limit 200MB" hint — keeps height compact */
[data-testid="stFileUploader"] section small {
    display: none;
}
/* Remove the default outer wrapper border/bg that duplicates styling */
[data-testid="stFileUploader"] > div {
    background: transparent !important;
    border: none !important;
    padding: 0 !important;
}

/* ── Remove default padding from main block ── */
.block-container {
    padding-top: 1rem !important;
    max-width: 960px;
}
</style>
""", unsafe_allow_html=True)



# ── Helpers ──────────────────────────────────────────────────────────────────

def format_timestamp(seconds: float) -> str:
    """Format seconds → MM:SS."""
    mins = int(seconds // 60)
    secs = int(seconds % 60)
    return f"{mins:02d}:{secs:02d}"


@st.cache_resource(show_spinner=False)
def load_whisper_model():
    """Load and cache the Whisper base model."""
    return whisper.load_model("tiny")


def transcribe_video(video_path: str):
    """
    Transcribe video with Whisper; return segments list.

    Raises:
        VideoFileError: if the file cannot be read or contains no detectable speech.
    """
    try:
        model = load_whisper_model()
        result = model.transcribe(video_path)
    except Exception as exc:
        logger.error("Whisper transcription failed: %s", traceback.format_exc())
        # Distinguish likely file-level problems from anything else.
        msg = str(exc).lower()
        if any(k in msg for k in ("no such file", "invalid data", "moov atom",
                                   "codec", "format", "container", "permission")):
            raise VideoFileError(
                "This video couldn't be processed — the file may be corrupted "
                "or in an unsupported format. Please try a different file."
            ) from exc
        # Unknown transcription error — treat as video problem too, since
        # the only input to this function is the video file.
        raise VideoFileError(
            "This video couldn't be processed. Please check the file and try again."
        ) from exc

    segments = result.get("segments", [])

    if not segments:
        raise VideoFileError(
            "No speech was detected in this video. "
            "Make sure the video has a clear audio track with spoken content."
        )

    return segments


def chunk_transcript(segments, chunk_duration: int = 35):
    """Group Whisper segments into ~chunk_duration-second windows."""
    if not segments:
        return []

    chunks, current, chunk_start = [], [], None

    for seg in segments:
        if chunk_start is None:
            chunk_start = seg["start"]
        current.append(seg)

        if (seg["end"] - chunk_start) >= chunk_duration:
            chunks.append({
                "start": chunk_start,
                "end": seg["end"],
                "text": " ".join(s["text"].strip() for s in current),
            })
            current, chunk_start = [], None

    if current:
        chunks.append({
            "start": chunk_start,
            "end": current[-1]["end"],
            "text": " ".join(s["text"].strip() for s in current),
        })

    return chunks


class _AnalysisError(Exception):
    """
    Internal: raised when the AI analysis pipeline fails for non-video reasons
    (bad API key, network error, unexpected response, etc.).
    Never shown verbatim to the user.
    """
    pass


def detect_hooks(chunks, category: str | None):
    """
    Send each chunk to Gemini 2.0 Flash.
    Returns a list of hook dicts for chunks rated hook-worthy.

    category=None means no category was chosen; the prompt will rely on
    universal hook triggers only (no category-specific cues injected).

    Raises:
        _AnalysisError: on any API / configuration / network failure.
            The caller should catch this and show a generic user message.
    """
    api_key = os.getenv("GEMINI_API_KEY", "").strip()
    if not api_key or api_key == "your_key_here":
        logger.error("detect_hooks: GEMINI_API_KEY is missing or placeholder.")
        raise _AnalysisError("No valid API key configured.")

    try:
        genai.configure(api_key=api_key)
        model = genai.GenerativeModel("gemini-3.6-flash")
    except Exception as exc:
        logger.error("detect_hooks: Failed to initialise Gemini client: %s", traceback.format_exc())
        raise _AnalysisError("Gemini client init failed.") from exc

    # Build category context only when the user actually chose one
    if category is not None:
        _cue_map = {
            "Education": "surprising facts, 'did you know' questions, common misconceptions, actionable takeaways.",
            "Fashion": "style transformations, trend callouts, styling hacks, aesthetic reveals.",
            "Food": "taste reactions, secret ingredients, satisfying techniques, controversial food takes.",
            "Real Estate": "price reveals, dream features, deal breakdowns, property tour highlights.",
            "Other": "engaging storytelling, relatable moments, plot twists, bold claims.",
        }
        cues = _cue_map.get(
            category,
            f"engaging storytelling, relatable moments, surprising facts, bold claims relevant to {category}.",
        )
        category_block = f"Category: {category}\nCategory-specific cues: {cues}\n"
    else:
        # No category selected — omit category lines entirely; universal triggers only
        category_block = ""

    hooks = []
    consecutive_failures = 0

    for chunk in chunks:
        s_fmt = format_timestamp(chunk["start"])
        e_fmt = format_timestamp(chunk["end"])

        prompt = f"""
You are an expert short-form video editor spotting viral hook moments for TikTok, Instagram Reels, and YouTube Shorts.

{category_block}Transcript Chunk ({s_fmt} – {e_fmt}):
"{chunk['text']}"

Universal hook triggers: curiosity gap, emotional spike, conflict, humor, plot twist, unexpected statement, bold claim.

Evaluate if this chunk contains a hook-worthy moment.
Return strictly valid JSON:
{{
    "is_hook": true or false,
    "hook_type": "Curiosity Gap / Emotional Spike / etc.",
    "description": "One-line description of the content and emotion/angle."
}}
"""
        try:
            resp = model.generate_content(
                prompt,
                generation_config={"response_mime_type": "application/json"},
            )
            data = json.loads(resp.text.strip())
            consecutive_failures = 0  # reset on success
            if data.get("is_hook"):
                hooks.append({
                    "start": chunk["start"],
                    "end": chunk["end"],
                    "timestamp_range": f"{s_fmt} – {e_fmt}",
                    "hook_type": data.get("hook_type", "Hook Moment"),
                    "description": data.get("description", "Engaging moment identified."),
                    "text": chunk["text"],
                })
        except Exception as exc:
            consecutive_failures += 1
            logger.error(
                "detect_hooks: chunk %s–%s failed (%d consecutive): %s",
                s_fmt, e_fmt, consecutive_failures, traceback.format_exc(),
            )
            # If every single chunk is failing, something is systemically wrong
            # (network outage, auth error, quota hit). Bail out early.
            if consecutive_failures >= min(3, len(chunks)):
                raise _AnalysisError(
                    f"All API calls failing. Last error: {exc}"
                ) from exc
            # Otherwise skip this chunk and continue

    return hooks


# ── Clip extraction ───────────────────────────────────────────────────────────

CLIP_DIR = os.path.join(tempfile.gettempdir(), "hook_clips")


def _ensure_clip_dir():
    os.makedirs(CLIP_DIR, exist_ok=True)


def extract_clip(source_path: str, start: float, end: float, clip_id: str) -> str | None:
    """
    Cut [start, end] from source_path using ffmpeg.
    clip_id is an arbitrary string used to name the output file (e.g. 'hook_1', 'search_30_65').
    Returns the path to the clip file, or None if ffmpeg is unavailable/fails.
    """
    _ensure_clip_dir()
    safe_id = clip_id.replace("/", "_").replace("\\", "_")
    out_path = os.path.join(CLIP_DIR, f"{safe_id}_{int(start)}_{int(end)}.mp4")

    if os.path.exists(out_path):
        return out_path  # reuse cached clip from this session

    duration = max(end - start, 1)
    cmd = [
        "ffmpeg", "-y",
        "-ss", str(start),
        "-i", source_path,
        "-t", str(duration),
        "-c:v", "libx264", "-preset", "ultrafast", "-crf", "26",
        "-c:a", "aac",
        "-movflags", "+faststart",
        out_path,
    ]
    try:
        proc = subprocess.run(
            cmd,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.PIPE,
            timeout=120,
        )
        if proc.returncode == 0 and os.path.exists(out_path):
            return out_path
        # ffmpeg ran but failed — log stderr for debugging, degrade silently
        logger.error(
            "extract_clip: ffmpeg exited %d for clip '%s': %s",
            proc.returncode, clip_id,
            proc.stderr.decode(errors="replace")[-1000:],
        )
    except FileNotFoundError:
        logger.warning("extract_clip: ffmpeg not found on PATH — clip previews disabled.")
    except subprocess.TimeoutExpired:
        logger.error("extract_clip: ffmpeg timed out for clip '%s'.", clip_id)
    except Exception:
        logger.error("extract_clip: unexpected error: %s", traceback.format_exc())

    return None


def cleanup_clips():
    """Remove all clip files (hook and search) from the clip directory."""
    if os.path.isdir(CLIP_DIR):
        for f in glob.glob(os.path.join(CLIP_DIR, "*.mp4")):
            try:
                os.remove(f)
            except OSError:
                pass


# ── Session state init ────────────────────────────────────────────────────────

for key in ("segments", "hooks", "source_video_path", "_chunk_errors", "search_preview"):
    if key not in st.session_state:
        st.session_state[key] = None


# ── UI: Header ────────────────────────────────────────────────────────────────

st.markdown("""
<div class="app-header">
    <h1>Clip Finder</h1>
    <p>Upload a video · AI finds the best hooks · Preview each clip instantly</p>
</div>
""", unsafe_allow_html=True)



# ── UI: Controls ──────────────────────────────────────────────────────────────

col_upload, col_cat = st.columns([1.9, 1.0], gap="large")

with col_upload:
    uploaded_file = st.file_uploader(
        "Video file",
        type=["mp4", "mov", "avi", "mkv", "webm"],
        label_visibility="collapsed",
    )

with col_cat:
    category = st.selectbox(
        "Category",
        options=[None, "Education", "Fashion", "Food", "Real Estate", "Other"],
        format_func=lambda x: "Category" if x is None else x,
        label_visibility="collapsed",
    )

# Custom category input — shown only when "Other" is selected
custom_category = ""
if category == "Other":
    custom_category = st.text_input(
        "Custom category",
        placeholder="e.g. Automotive, Travel, Tech Reviews…",
        label_visibility="collapsed",
    )

# Resolve the effective category label passed to the AI.
# None means the user left the placeholder — detect_hooks will use universal criteria only.
if category is None:
    effective_category = None
elif category == "Other" and custom_category.strip():
    effective_category = custom_category.strip()
else:
    effective_category = category

# Vertical spacing, then centred "Detect Clip" button
st.write("")
_, btn_col, _ = st.columns([1.5, 1, 1.5])
with btn_col:
    detect_btn = st.button(
        "Detect Clip",
        use_container_width=True,
    )


# ── Processing ────────────────────────────────────────────────────────────────

if detect_btn:
    if uploaded_file is None:
        st.error("Please upload a video file first.")
    else:
        # Clean up old clips before a fresh run
        cleanup_clips()
        st.session_state["_chunk_errors"] = []

        with st.spinner("Processing your video…"):
            # Persist video to a temp file for the duration of this run
            suffix = os.path.splitext(uploaded_file.name)[-1] or ".mp4"
            tmp = tempfile.NamedTemporaryFile(delete=False, suffix=suffix)
            tmp.write(uploaded_file.read())
            tmp.close()
            temp_video_path = tmp.name

            try:
                segments = transcribe_video(temp_video_path)
                chunks = chunk_transcript(segments, chunk_duration=35)
                hooks = detect_hooks(chunks, effective_category)

                st.session_state["segments"] = segments
                st.session_state["hooks"] = hooks
                # Keep the source file alive for clip extraction below
                st.session_state["source_video_path"] = temp_video_path

            except VideoFileError as exc:
                # Problem is with the uploaded file itself — show a clear message.
                logger.error("VideoFileError: %s", traceback.format_exc())
                st.error(f"❌ {exc}")
                os.remove(temp_video_path)
                st.stop()

            except _AnalysisError:
                # API / network / configuration failure — log full details,
                # show only a generic message to the user.
                logger.error("_AnalysisError during hook detection: %s", traceback.format_exc())
                print("[hook_detector] Analysis error:", traceback.format_exc(), flush=True)
                st.error(
                    "Something went wrong while processing. "
                    "Please try again in a moment."
                )
                os.remove(temp_video_path)
                st.stop()

            except Exception:
                # Unexpected code-level exception — log it, show a generic message.
                logger.error("Unexpected exception: %s", traceback.format_exc())
                print("[hook_detector] Unexpected error:", traceback.format_exc(), flush=True)
                st.error(
                    "Something went wrong while processing. "
                    "Please try again in a moment."
                )
                os.remove(temp_video_path)
                st.stop()


# ── Results ───────────────────────────────────────────────────────────────────

hooks = st.session_state.get("hooks")
segments = st.session_state.get("segments")
source_path = st.session_state.get("source_video_path")

if hooks is not None:
    st.markdown("<hr>", unsafe_allow_html=True)

    # ── Hook cards ────────────────────────────────────────────────────────
    hook_count = len(hooks)
    count_label = (
        f"**{hook_count} clip{'s' if hook_count != 1 else ''} detected**"
        if hook_count > 0
        else ""
    )

    st.markdown(
        f'<p class="section-title">🎯 Detected Clips &nbsp;'
        f'<span style="color:#6b7280;font-weight:400;font-size:0.85rem;">{count_label}</span></p>',
        unsafe_allow_html=True,
    )

    if not hooks:
        st.markdown("""
        <div class="empty-state">
            <div class="icon">🔍</div>
            <div>No hook-worthy moments were found in this video.</div>
            <div style="margin-top:0.35rem;font-size:0.82rem;">
                Try a different category or a longer video with more spoken content.
            </div>
        </div>
        """, unsafe_allow_html=True)
    else:
        for idx, hook in enumerate(hooks, 1):
            clip_path = None
            if source_path and os.path.exists(source_path):
                clip_path = extract_clip(source_path, hook["start"], hook["end"], f"hook_{idx}")

            # Card shell
            st.markdown('<div class="hook-card">', unsafe_allow_html=True)

            if clip_path:
                # Two-column layout: video left, info right
                vid_col, info_col = st.columns([1.4, 2])
                with vid_col:
                    with open(clip_path, "rb") as vf:
                        clip_bytes = vf.read()
                    st.video(clip_bytes, format="video/mp4")
                    ts_safe = hook["timestamp_range"].replace(" ", "").replace(":", "-").replace("–", "_")
                    st.download_button(
                        label="⬇ Download clip",
                        data=clip_bytes,
                        file_name=f"hook_{idx}_{ts_safe}.mp4",
                        mime="video/mp4",
                        key=f"dl_hook_{idx}",
                        use_container_width=True,
                    )
            else:
                info_col = st.container()

            with info_col:
                st.markdown(
                    f'<div class="hook-meta">'
                    f'<span class="hook-badge">{hook["hook_type"]}</span>'
                    f'<span class="hook-ts">⏱ {hook["timestamp_range"]}</span>'
                    f'</div>'
                    f'<p class="hook-desc">{hook["description"]}</p>'
                    f'<p class="hook-snippet">"{hook["text"][:200]}{"…" if len(hook["text"]) > 200 else ""}"</p>',
                    unsafe_allow_html=True,
                )

            st.markdown("</div>", unsafe_allow_html=True)

    # ── Keyword search (collapsible) ───────────────────────────────────────
    if segments:
        st.markdown("<hr>", unsafe_allow_html=True)
        with st.expander("🔍 Search transcript", expanded=False):
            search_query = st.text_input(
                "Keyword or phrase",
                placeholder="e.g. mortgage, secret ingredient…",
                label_visibility="collapsed",
            )
            if search_query:
                matches = [
                    seg for seg in segments
                    if search_query.lower() in seg["text"].lower()
                ]
                if matches:
                    st.success(f"{len(matches)} match{'es' if len(matches) != 1 else ''} found")

                    # Track which segment the user wants to preview.
                    # search_preview stores (start, end) of the active segment.
                    preview_key = st.session_state.get("search_preview")

                    for i, seg in enumerate(matches):
                        s = format_timestamp(seg["start"])
                        e = format_timestamp(seg["end"])
                        is_active = preview_key == (seg["start"], seg["end"])

                        # Row: timestamp button + transcript text
                        ts_col, text_col = st.columns([1, 3])
                        with ts_col:
                            btn_label = f"{'▼' if is_active else '▶'} {s} – {e}"
                            if st.button(
                                btn_label,
                                key=f"search_ts_{i}_{int(seg['start'])}",
                                use_container_width=True,
                            ):
                                if is_active:
                                    # Second click collapses the preview
                                    st.session_state["search_preview"] = None
                                else:
                                    st.session_state["search_preview"] = (seg["start"], seg["end"])
                                st.rerun()

                        with text_col:
                            st.markdown(
                                f'<div style="padding:0.45rem 0;color:#d1d5db;font-size:0.88rem;">'
                                f'{seg["text"].strip()}'
                                f'</div>',
                                unsafe_allow_html=True,
                            )

                        # Inline clip preview for the active segment
                        if is_active and source_path and os.path.exists(source_path):
                            clip_id = f"search_{int(seg['start'])}_{int(seg['end'])}"
                            clip_path = extract_clip(
                                source_path, seg["start"], seg["end"], clip_id
                            )
                            if clip_path:
                                with open(clip_path, "rb") as vf:
                                    clip_bytes = vf.read()
                                st.video(clip_bytes, format="video/mp4")
                                ts_safe = f"{s}_{e}".replace(":", "-")
                                st.download_button(
                                    label="⬇ Download clip",
                                    data=clip_bytes,
                                    file_name=f"search_{ts_safe}.mp4",
                                    mime="video/mp4",
                                    key=f"dl_search_{i}_{int(seg['start'])}",
                                )
                            else:
                                st.caption("⚠️ Clip preview unavailable — ffmpeg may not be installed.")

                        st.markdown(
                            '<div style="border-bottom:1px solid #1f2937;margin:0.1rem 0 0.6rem;"></div>',
                            unsafe_allow_html=True,
                        )
                else:
                    st.info(f'No matches for "{search_query}".')
