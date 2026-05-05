import streamlit as st
import os
import time

try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass

import pipeline as pl
import reminders as rm
import live_stream as ls

try:
    from streamlit_webrtc import webrtc_streamer, WebRtcMode, RTCConfiguration
    WEBRTC_AVAILABLE = True
except ImportError:
    WEBRTC_AVAILABLE = False


# ── Page config ───────────────────────────────────────────────────────────────
st.set_page_config(
    page_title="MeetSync · AI Meeting Synthesizer",
    page_icon="🎙️",
    layout="wide",
    initial_sidebar_state="expanded",
)

rm.start_notifier()


# ── CSS (dark theme) ──────────────────────────────────────────────────────────
st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=DM+Mono:wght@300;400;500&family=DM+Sans:wght@300;400;500;600&display=swap');

html, body, [class*="css"] { font-family: 'DM Sans', sans-serif; }
.stApp { background: #0d0d0f; color: #e8e4dc; }
[data-testid="stSidebar"] { background: #111114; border-right: 1px solid #222228; }
[data-testid="stSidebar"] * { color: #a0998e !important; }
[data-testid="stSidebar"] h1,[data-testid="stSidebar"] h2,
[data-testid="stSidebar"] h3,[data-testid="stSidebar"] label { color: #e8e4dc !important; }
header[data-testid="stHeader"] { display: none; }
.main .block-container { padding: 2rem 2.5rem 4rem; max-width: 1100px; }

.hero-title { font-family: 'DM Mono', monospace; font-size: 2.6rem; font-weight: 400; color: #e8e4dc; letter-spacing: -0.03em; margin: 0 0 0.4rem; line-height: 1.1; }
.hero-sub { font-size: 0.95rem; color: #5a5650; font-weight: 300; font-family: 'DM Mono', monospace; margin-bottom: 2rem; }
.tag-pill { display: inline-block; background: #1a1a1e; border: 1px solid #2a2a32; border-radius: 100px; padding: 3px 12px; font-size: 0.7rem; font-family: 'DM Mono', monospace; color: #5a8a6a; margin-right: 6px; }
.section-label { font-family: 'DM Mono', monospace; font-size: 0.7rem; letter-spacing: 0.12em; color: #4a4842; text-transform: uppercase; margin: 2rem 0 0.8rem; padding-bottom: 0.4rem; border-bottom: 1px solid #1a1a1e; }

.step-card { background: #111114; border: 1px solid #1e1e24; border-radius: 10px; padding: 0.85rem 1.1rem; margin-bottom: 0.5rem; display: flex; align-items: center; gap: 12px; }
.step-dot { width: 8px; height: 8px; border-radius: 50%; flex-shrink: 0; }
.dot-idle { background: #2a2a32; }
.dot-running { background: #d4a44c; animation: pulse 1s infinite; }
.dot-done { background: #4a8a62; }
.dot-error { background: #8a4a4a; }
.dot-skip { background: #2a2a32; opacity: 0.4; }
@keyframes pulse { 0%,100%{opacity:1} 50%{opacity:0.3} }
.step-name { font-family: 'DM Mono', monospace; font-size: 0.8rem; color: #a0998e; flex: 1; }
.step-model { font-family: 'DM Mono', monospace; font-size: 0.7rem; color: #3a3a42; }

.speaker-badge { display: inline-block; padding: 2px 10px; border-radius: 100px; font-size: 0.7rem; font-family: 'DM Mono', monospace; font-weight: 500; }
.tx-entry { padding: 0.7rem 0; border-bottom: 1px solid #1a1a1e; line-height: 1.6; }
.tx-time { font-family: 'DM Mono', monospace; font-size: 0.7rem; color: #3a3a42; margin-bottom: 4px; }
.tx-text { font-size: 0.88rem; color: #c8c4bc; }
.live-tx-entry { padding: 0.5rem 0.8rem; background: #0f1410; border-left: 2px solid #4a7a5a; border-radius: 0 6px 6px 0; margin-bottom: 0.4rem; }

.action-card { background: #111114; border: 1px solid #1e2820; border-left: 3px solid #4a7a5a; border-radius: 0 8px 8px 0; padding: 0.85rem 1rem; margin-bottom: 0.5rem; }
.action-owner { font-family: 'DM Mono', monospace; font-size: 0.7rem; color: #4a7a5a; margin-bottom: 4px; }
.action-text { font-size: 0.86rem; color: #c8c4bc; }
.action-deadline { font-family: 'DM Mono', monospace; font-size: 0.68rem; color: #3a3a42; margin-top: 4px; }

.reminder-card { background: #111114; border: 1px solid #1e1e24; border-radius: 10px; padding: 0.9rem 1.1rem; margin-bottom: 0.5rem; }
.reminder-card.overdue { border-left: 3px solid #8a4a4a; }
.reminder-card.due-soon { border-left: 3px solid #d4a44c; }
.reminder-card.completed { opacity: 0.5; }
.rem-task { font-size: 0.86rem; color: #c8c4bc; margin-bottom: 4px; }
.rem-meta { font-family: 'DM Mono', monospace; font-size: 0.7rem; color: #5a5650; }

.metric-row { display: flex; gap: 12px; margin-bottom: 1.2rem; }
.metric-card { flex: 1; background: #111114; border: 1px solid #1e1e24; border-radius: 10px; padding: 0.9rem 1.1rem; }
.metric-val { font-family: 'DM Mono', monospace; font-size: 1.7rem; font-weight: 300; color: #e8e4dc; line-height: 1; margin-bottom: 4px; }
.metric-lbl { font-size: 0.72rem; color: #4a4842; letter-spacing: 0.06em; text-transform: uppercase; }

.rec-pill { background: #201018; border: 1px solid #401820; border-radius: 8px; padding: 0.7rem 1rem; text-align: center; margin-bottom: 0.6rem; }
.rec-pill .dot { display: inline-block; width: 8px; height: 8px; border-radius: 50%; background: #d44a4a; margin-right: 8px; animation: pulse 1.5s infinite; vertical-align: middle; }
.rec-pill .label { color: #d44a4a; font-family: 'DM Mono', monospace; font-size: 0.78rem; vertical-align: middle; }

.stButton > button { background: #1a2820 !important; color: #7abd9a !important; border: 1px solid #2a4838 !important; border-radius: 8px !important; font-family: 'DM Mono', monospace !important; font-size: 0.8rem !important; padding: 0.55rem 1.3rem !important; }
.stButton > button:hover { background: #223830 !important; }
.stButton > button[kind="primary"] { background: #3a6a4a !important; color: #c8f0d0 !important; border-color: #4a8a5a !important; }

[data-testid="stFileUploader"] { background: #111114; border: 1px dashed #2a2a36; border-radius: 10px; padding: 0.8rem; }
[data-testid="stFileUploader"] * { color: #a0998e !important; }
.stTextArea textarea { background: #111114 !important; color: #c8c4bc !important; border-color: #2a2a36 !important; font-family: 'DM Mono', monospace !important; font-size: 0.82rem !important; }
.stSelectbox > div > div { background: #111114 !important; border-color: #2a2a36 !important; }
.stTabs [data-baseweb="tab-list"] { background: #111114; border-radius: 8px; border: 1px solid #1e1e24; }
.stTabs [data-baseweb="tab"] { color: #5a5650 !important; font-family: 'DM Mono', monospace; font-size: 0.78rem; }
.stTabs [aria-selected="true"] { color: #a0dba8 !important; }
.stTabs [data-baseweb="tab-highlight"] { background: #4a7a5a !important; }
::-webkit-scrollbar { width: 4px; }
::-webkit-scrollbar-thumb { background: #2a2a32; border-radius: 2px; }
</style>
""", unsafe_allow_html=True)


# ── Sidebar ───────────────────────────────────────────────────────────────────
with st.sidebar:
    st.markdown("### 🎙️ MeetSync")
    st.caption("OpenAI-powered")
    st.markdown("---")

    api_key = st.text_input(
        "OpenAI API Key",
        type="password",
        value=os.environ.get("OPENAI_API_KEY", ""),
        help="Get one at platform.openai.com/api-keys. Stored locally only.",
    )
    if api_key and not api_key.startswith("sk-"):
        st.warning("OpenAI keys usually start with `sk-`")

    st.markdown("**Models**")
    st.markdown("""
    <div style="font-family:'DM Mono',monospace;font-size:0.72rem;color:#5a5650;line-height:1.7">
    Transcription: <span style="color:#7abd9a">whisper-1</span><br>
    Synthesis: <span style="color:#7abd9a">gpt-4o-mini</span>
    </div>
    """, unsafe_allow_html=True)

    st.markdown("---")
    st.markdown("**Options**")
    enable_speaker_attr = st.toggle("Speaker attribution (via GPT)", value=True,
                                     help="Whisper API doesn't do diarization. GPT will guess speaker turns from conversation cues.")
    language = st.selectbox("Language", ["Auto-detect", "English", "Arabic", "French", "Spanish", "German"])
    auto_remind = st.toggle("Auto-create reminders", value=True)

    st.markdown("---")
    st.markdown("""
    <div style="font-family:'DM Mono',monospace;font-size:0.7rem;color:#3a3a42;line-height:1.8">
    Whisper API: ~$0.006/min<br>
    GPT-4o-mini: ~$0.15/1M tokens<br>
    1-hour meeting ≈ $0.40-0.60
    </div>
    """, unsafe_allow_html=True)


# ── Header ────────────────────────────────────────────────────────────────────
st.markdown("""
<div class="hero-title">MeetSync</div>
<div class="hero-sub">openai-powered meeting synthesizer · live transcription</div>
<div style="margin-bottom:1.5rem">
  <span class="tag-pill">whisper-1</span>
  <span class="tag-pill">gpt-4o-mini</span>
  <span class="tag-pill">live streaming</span>
  <span class="tag-pill">reminders</span>
</div>
""", unsafe_allow_html=True)


# ── Pipeline rendering helpers ────────────────────────────────────────────────

PIPELINE_STEPS = [
    ("Loading file",        "python/tinytag"),
    ("Transcription",       "whisper-1 (OpenAI)"),
    ("Speaker attribution", "gpt-4o-mini"),
    ("Merging",             "alignment"),
    ("Synthesis",           "gpt-4o-mini"),
    ("Building output",     "post-processing"),
]


def render_pipeline(statuses, placeholder, skip_indices=None):
    skip_indices = skip_indices or set()
    html = ""
    for i, (name, model) in enumerate(PIPELINE_STEPS):
        s = "skip" if i in skip_indices else statuses[i]
        dot_cls = {"idle": "dot-idle", "running": "dot-running",
                   "done": "dot-done", "error": "dot-error",
                   "skip": "dot-skip"}.get(s, "dot-idle")
        suffix = " (skipped)" if s == "skip" else ""
        html += f"""
        <div class="step-card">
          <div class="step-dot {dot_cls}"></div>
          <span class="step-name">{name}{suffix}</span>
          <span class="step-model">{model}</span>
        </div>"""
    placeholder.markdown(html, unsafe_allow_html=True)


def render_results(result):
    st.markdown('<div class="section-label">Summary</div>', unsafe_allow_html=True)
    st.markdown(f"""
    <div class="metric-row">
      <div class="metric-card"><div class="metric-val">{result['duration']}</div><div class="metric-lbl">Duration</div></div>
      <div class="metric-card"><div class="metric-val">{result['speakers']}</div><div class="metric-lbl">Speakers</div></div>
      <div class="metric-card"><div class="metric-val">{result['segments']}</div><div class="metric-lbl">Segments</div></div>
      <div class="metric-card"><div class="metric-val">{result['confidence']}</div><div class="metric-lbl">Engine</div></div>
    </div>
    """, unsafe_allow_html=True)

    tab1, tab2, tab3 = st.tabs(["📝  Minutes", "🎙  Transcript", "✅  Action items"])

    with tab1:
        st.markdown(result["minutes"])
        st.download_button("⬇  Download minutes (.md)", result["minutes"],
                           file_name="meeting_minutes.md", mime="text/markdown")

    with tab2:
        if result["transcript"]:
            speakers = list(dict.fromkeys(e["speaker"] for e in result["transcript"]))
            selected = st.multiselect("Filter by speaker", speakers, default=speakers, key=f"spk_filter_{id(result)}")
            for entry in result["transcript"]:
                if entry["speaker"] not in selected:
                    continue
                st.markdown(f"""
                <div class="tx-entry">
                  <div class="tx-time">{entry['time']}</div>
                  <span class="speaker-badge" style="background:{entry['bg']};color:{entry['color']};margin-bottom:6px;display:inline-block">{entry['speaker']}</span>
                  <div class="tx-text">{entry['text']}</div>
                </div>
                """, unsafe_allow_html=True)
            transcript_text = "\n\n".join(f"[{e['time']}] {e['speaker']}:\n{e['text']}" for e in result["transcript"])
            st.download_button("⬇  Download transcript (.txt)", transcript_text,
                               file_name="transcript.txt", mime="text/plain")
        else:
            st.info("No transcript available.")

    with tab3:
        if not result["actions"]:
            st.info("No action items detected.")
        priority_colors = {"high": "#8a4a4a", "medium": "#8a7a3a", "low": "#4a4842"}
        for action in result["actions"]:
            pc = priority_colors.get(action.get("priority", "medium"), "#4a4842")
            st.markdown(f"""
            <div class="action-card">
              <div class="action-owner">{action['owner']}</div>
              <div class="action-text">{action['text']}</div>
              <div class="action-deadline">Due: {action['deadline']} &nbsp;·&nbsp;
                <span style="color:{pc}">{action.get('priority','medium').upper()}</span>
              </div>
            </div>
            """, unsafe_allow_html=True)


def process_with_pipeline(run_fn, **kwargs):
    """Show pipeline UI, run, store result, auto-create reminders."""
    skip = set()
    kind = kwargs.pop("input_kind", None)
    if kind == "text":
        skip = {0, 1, 2}
    elif kind == "live":
        skip = {0, 1}   # audio + transcription already done in live mode
    elif not kwargs.get("enable_speaker_attr", True):
        skip = {2}

    st.markdown('<div class="section-label">Pipeline</div>', unsafe_allow_html=True)
    placeholder = st.empty()
    statuses = ["idle"] * len(PIPELINE_STEPS)
    render_pipeline(statuses, placeholder, skip)

    def cb(i, s):
        statuses[i] = s
        render_pipeline(statuses, placeholder, skip)

    try:
        result = run_fn(status_cb=cb, **kwargs)
        st.session_state["last_result"] = result
        st.success("✓ Processing complete")

        if auto_remind and result.get("actions"):
            count = rm.add_actions_from_meeting(result["actions"], meeting_id=str(id(result)))
            if count:
                st.info(f"⏰ {count} reminder(s) created — check the **Reminders** tab")
        return result
    except RuntimeError as e:
        err_msg = str(e)
        cause = getattr(e, "__cause__", None)
        if cause:
            err_msg += f"\n\nCaused by: {type(cause).__name__}: {cause}"
        st.error(f"Pipeline error:\n\n{err_msg}")
        with st.expander("Full traceback (for debugging)", expanded=False):
            import traceback
            st.code(traceback.format_exc())
        return None


# ── MAIN UI — 5 tabs ──────────────────────────────────────────────────────────
mode_upload, mode_live, mode_video, mode_text, mode_reminders = st.tabs([
    "🎵  Upload audio",
    "🔴  Live stream",
    "🎥  Video file",
    "📄  Paste text",
    "⏰  Reminders",
])


# ───────────────── MODE 1 · Upload audio ──────────────────────────────────────
with mode_upload:
    st.markdown('<div class="section-label">Upload meeting audio</div>', unsafe_allow_html=True)
    audio_file = st.file_uploader(
        "Audio file",
        type=["wav", "mp3", "m4a", "ogg", "flac", "webm"],
        label_visibility="collapsed",
        key="upload_audio",
    )
    st.caption("WAV · MP3 · M4A · OGG · FLAC · WebM (Max 25MB)")

    if audio_file:
        col1, _ = st.columns([2, 5])
        with col1:
            if st.button("▶  Process audio", type="primary", use_container_width=True, key="btn_audio"):
                if not api_key:
                    st.error("⚠ OpenAI API key missing. Add `OPENAI_API_KEY` to `.env` or paste in sidebar.")
                else:
                    file_bytes = audio_file.read()
                    suffix = "." + audio_file.name.rsplit(".", 1)[-1].lower()
                    result = process_with_pipeline(
                        pl.run_audio_pipeline,
                        file_bytes=file_bytes,
                        file_suffix=suffix,
                        api_key=api_key,
                        language=language,
                        enable_speaker_attr=enable_speaker_attr,
                    )
                    if result:
                        render_results(result)


# ───────────────── MODE 2 · Live stream (the headline feature) ────────────────
with mode_live:
    st.markdown('<div class="section-label">Live mic + webcam stream</div>', unsafe_allow_html=True)
    st.caption("Speak into your mic and watch the transcript appear chunk-by-chunk. Click Stop to generate the full minutes.")

    if not WEBRTC_AVAILABLE:
        st.error("⚠ Run: `pip install streamlit-webrtc av`  then restart the app.")
    elif not api_key:
        st.error("⚠ Set OPENAI_API_KEY in .env or sidebar before recording.")
    else:
        rtc_cfg = RTCConfiguration({"iceServers": [{"urls": ["stun:stun.l.google.com:19302"]}]})

        col_video, col_controls = st.columns([3, 2])

        with col_video:
            ctx = webrtc_streamer(
                key="meetsync-live",
                mode=WebRtcMode.SENDRECV,
                rtc_configuration=rtc_cfg,
                media_stream_constraints={"audio": True, "video": True},
                audio_frame_callback=ls.audio_frame_callback,
                video_frame_callback=ls.video_frame_callback,
                async_processing=True,
            )

        with col_controls:
            st.markdown("**Recording controls**")
            is_streaming = ctx.state.playing if ctx else False
            is_rec = ls.is_recording()

            if is_streaming and not is_rec:
                if st.button("⏺  Start recording", type="primary",
                             use_container_width=True, key="btn_start_rec"):
                    ls.start_recording(api_key=api_key, language=language)
                    st.rerun()

            elif is_rec:
                elapsed = ls.get_elapsed_seconds()
                st.markdown(f"""
                <div class="rec-pill">
                  <span class="dot"></span>
                  <span class="label">REC &nbsp; {int(elapsed//60):02d}:{int(elapsed%60):02d}</span>
                </div>
                """, unsafe_allow_html=True)

                if st.button("⏹  Stop & generate minutes", type="primary",
                             use_container_width=True, key="btn_stop_rec"):
                    with st.spinner("Stopping & flushing final chunk..."):
                        captured = ls.stop_recording()
                    st.session_state["live_captured"] = captured
                    st.rerun()

                err = ls.get_error()
                if err:
                    st.error(f"Last API error: {err}")
            else:
                st.markdown("""
                <div style="font-family:'DM Mono',monospace;font-size:0.74rem;
                            color:#5a5650;line-height:1.7">
                  1. Click START in the video panel<br>
                  2. Allow camera + microphone<br>
                  3. Click ⏺ to begin recording<br>
                  4. Speak — transcript appears below<br>
                  5. Click ⏹ to generate minutes
                </div>
                """, unsafe_allow_html=True)

        # ── Live transcript display ──
        if is_rec or ls.get_live_segments():
            st.markdown('<div class="section-label">Live transcript</div>', unsafe_allow_html=True)
            live_segments = ls.get_live_segments()
            if live_segments:
                # Show last 20 chunks
                for seg in live_segments[-20:]:
                    ts = pl.fmt_time(seg["start"])
                    st.markdown(f"""
                    <div class="live-tx-entry">
                      <div class="tx-time">{ts}</div>
                      <div class="tx-text">{seg['text']}</div>
                    </div>
                    """, unsafe_allow_html=True)
            else:
                st.markdown("""
                <div style="color:#3a3a42;font-family:'DM Mono',monospace;
                            font-size:0.78rem;padding:1rem">
                  Listening... first chunk appears after ~5 seconds.
                </div>
                """, unsafe_allow_html=True)

            # Auto-refresh every 2 seconds while recording
            if is_rec:
                time.sleep(2)
                st.rerun()

        # ── After Stop: run synthesis ──
        if "live_captured" in st.session_state:
            captured = st.session_state["live_captured"]
            st.success(f"✓ Captured {captured['duration']:.1f}s · {len(captured['segments'])} chunks")

            if captured["frame"] is not None:
                with st.expander("Final webcam frame", expanded=False):
                    st.image(captured["frame"], use_container_width=True)

            if not captured["segments"]:
                st.warning("No transcript chunks captured. Make sure you spoke during recording.")
                if st.button("Reset", key="btn_reset_live"):
                    del st.session_state["live_captured"]
                    st.rerun()
            else:
                col1, col2 = st.columns([2, 5])
                with col1:
                    if st.button("▶  Generate minutes", type="primary", key="btn_synth_live"):
                        result = process_with_pipeline(
                            pl.run_live_pipeline,
                            waveform=captured["waveform"],
                            duration=captured["duration"],
                            api_key=api_key,
                            live_segments=captured["segments"],
                            enable_speaker_attr=enable_speaker_attr,
                            input_kind="live",
                        )
                        if result:
                            render_results(result)
                            del st.session_state["live_captured"]
                with col2:
                    if st.button("Discard recording", key="btn_discard_live"):
                        del st.session_state["live_captured"]
                        st.rerun()


# ───────────────── MODE 3 · Video file ────────────────────────────────────────
with mode_video:
    st.markdown('<div class="section-label">Upload meeting video</div>', unsafe_allow_html=True)
    video_file = st.file_uploader(
        "Video file",
        type=["mp4", "mov", "avi", "mkv", "webm"],
        label_visibility="collapsed",
        key="upload_video",
    )
    st.caption("File is sent directly to Whisper API. (Max 25MB)")

    if video_file:
        col1, _ = st.columns([2, 5])
        with col1:
            if st.button("▶  Process video", type="primary", use_container_width=True, key="btn_video"):
                if not api_key:
                    st.error("⚠ OpenAI API key missing.")
                else:
                    file_bytes = video_file.read()
                    suffix = "." + video_file.name.rsplit(".", 1)[-1].lower()
                    result = process_with_pipeline(
                        pl.run_audio_pipeline,
                        file_bytes=file_bytes,
                        file_suffix=suffix,
                        api_key=api_key,
                        language=language,
                        enable_speaker_attr=enable_speaker_attr,
                    )
                    if result:
                        render_results(result)


# ───────────────── MODE 4 · Paste text ────────────────────────────────────────
with mode_text:
    st.markdown('<div class="section-label">Paste meeting transcript</div>', unsafe_allow_html=True)
    st.caption("Format: prefix lines with 'Speaker: ' or just paste raw text.")
    text_input = st.text_area(
        "Transcript text",
        height=300,
        placeholder="Mahmoud: Let's review Q3 goals.\nHabiba: I'll prepare benchmarks by Thursday.",
        label_visibility="collapsed",
        key="text_transcript",
    )

    if text_input.strip():
        col1, _ = st.columns([2, 5])
        with col1:
            if st.button("▶  Synthesize from text", type="primary", use_container_width=True, key="btn_text"):
                if not api_key:
                    st.error("⚠ OpenAI API key missing.")
                else:
                    result = process_with_pipeline(
                        pl.run_text_pipeline,
                        text=text_input,
                        api_key=api_key,
                        input_kind="text",
                    )
                    if result:
                        render_results(result)


# ───────────────── MODE 5 · Reminders ─────────────────────────────────────────
with mode_reminders:
    st.markdown('<div class="section-label">Action item reminders</div>', unsafe_allow_html=True)
    st.caption("Stored locally at ~/.meetsync/reminders.db. Desktop notifications fire when due within 1 hour.")

    with st.expander("➕  Add reminder manually", expanded=False):
        c1, c2, c3, c4 = st.columns([2, 4, 2, 1])
        with c1:
            new_owner = st.text_input("Owner", placeholder="Name", key="new_owner")
        with c2:
            new_task = st.text_input("Task", placeholder="What to do", key="new_task")
        with c3:
            new_deadline = st.text_input("Deadline", placeholder="Friday / in 3 days", key="new_deadline")
        with c4:
            new_priority = st.selectbox("Priority", ["high", "medium", "low"], index=1, key="new_priority")

        if st.button("Add reminder", key="btn_add_rem"):
            if new_owner and new_task:
                rid = rm.add_reminder(new_owner, new_task, new_deadline or "TBD", new_priority)
                st.success(f"✓ Reminder #{rid} added")
                st.rerun()
            else:
                st.warning("Owner and task are required.")

    show_completed = st.toggle("Show completed", value=False, key="show_completed")
    rems = rm.list_reminders(only_pending=not show_completed)

    if not rems:
        st.info("No reminders yet. Process a meeting or add one manually.")
    else:
        from datetime import datetime
        now = datetime.now()
        for r in rems:
            cls = "reminder-card"
            status_text = ""
            if r["completed"]:
                cls += " completed"
                status_text = "✓ DONE"
            elif r["due_at"]:
                try:
                    due = datetime.fromisoformat(r["due_at"])
                    if due < now:
                        cls += " overdue"; status_text = "⚠ OVERDUE"
                    elif (due - now).total_seconds() < 24 * 3600:
                        cls += " due-soon"; status_text = "⏰ DUE SOON"
                except (ValueError, TypeError): pass

            col_card, col_btn = st.columns([6, 1])
            with col_card:
                pc = {"high": "#8a4a4a", "medium": "#8a7a3a", "low": "#4a4842"}.get(r["priority"], "#4a4842")
                st.markdown(f"""
                <div class="{cls}">
                  <div class="rem-task">{r['task']}</div>
                  <div class="rem-meta">
                    {r['owner']} &nbsp;·&nbsp;
                    due {r['deadline']} &nbsp;·&nbsp;
                    <span style="color:{pc}">{r['priority'].upper()}</span>
                    {f'&nbsp;·&nbsp;<span style="color:#d4a44c">{status_text}</span>' if status_text else ''}
                  </div>
                </div>
                """, unsafe_allow_html=True)
            with col_btn:
                if not r["completed"]:
                    if st.button("✓", key=f"complete_{r['id']}", help="Mark complete"):
                        rm.mark_completed(r["id"]); st.rerun()
                else:
                    if st.button("✕", key=f"delete_{r['id']}", help="Delete"):
                        rm.delete_reminder(r["id"]); st.rerun()