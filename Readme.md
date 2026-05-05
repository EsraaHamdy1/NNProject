# 🎙️ MeetSync — OpenAI-Powered Meeting Synthesizer

Real-time meeting assistant powered by **OpenAI Whisper API** for transcription and **GPT-4o-mini** for synthesis. Includes live mic+webcam streaming with chunk-by-chunk transcription as you speak.

## Features

- **🎵 Upload audio** — Process recorded meetings (WAV, MP3, M4A, OGG, FLAC, WebM)
- **🔴 Live stream** — Mic + webcam streaming with **live transcript appearing as you speak**
- **🎥 Video file** — Auto-extracts audio and transcribes (MP4, MOV, AVI, MKV, WebM)
- **📄 Paste text** — Skip ASR, generate minutes from existing transcripts
- **⏰ Reminders** — Auto-creates reminders from action items, fires desktop notifications

## Why OpenAI APIs Instead of Local Models?

- **No GPU required** — runs on any laptop
- **No model downloads** — no waiting for 3 GB Whisper or 4 GB Mistral
- **Better quality** — GPT-4o-mini produces cleaner action items than Mistral-7B
- **Always works** — no torch/torchcodec/bitsandbytes/CUDA version mismatches

**Trade-off:** Costs money (~$0.40-0.60 per hour of meeting), and audio is sent to OpenAI servers. Don't use for confidential meetings.

## How Live Transcription Works

1. Browser captures mic + webcam via WebRTC
2. Audio is buffered in 5-second chunks
3. Each chunk sent to OpenAI Whisper API in a background thread
4. Transcript chunks appear in the UI ~6 seconds after you speak
5. Click **Stop** → full audio + chunks → GPT-4o-mini → minutes + action items + reminders

The Whisper API doesn't natively support speaker diarization, so GPT-4o-mini infers speaker turns from conversational cues ("I think...", "Yes, but...", question/answer patterns).

---

## Installation


### 1 — Set up Python environment

```bash
python -m venv venv
venv\Scripts\activate          # Windows
# source venv/bin/activate     # macOS / Linux

pip install -r requirements.txt
```

### 3 — Get an OpenAI API key

1. Go to https://platform.openai.com/api-keys
2. Create a key (starts with `sk-...`)
3. Add billing to your OpenAI account (you need a paid balance — even $5 lasts a long time for this app)

### 4 — Save your key to `.env`

```bash
copy .env.example .env         # Windows
# cp .env.example .env         # macOS / Linux
```

Open `.env` and replace `sk-paste_your_openai_key_here` with your real key.

> ⚠️ `.env` is in `.gitignore` — never commit it.

### 5 — Run

```bash
streamlit run app.py
```

Browser opens at http://localhost:8501.

## Estimated Costs

| Meeting length | Whisper API | GPT-4o-mini | Total |
|----------------|-------------|-------------|-------|
| 15 min         | $0.09       | ~$0.05      | ~$0.14 |
| 30 min         | $0.18       | ~$0.10      | ~$0.28 |
| 60 min         | $0.36       | ~$0.20      | ~$0.56 |

For higher quality on long meetings, switch `GPT_MODEL` in `pipeline.py` to `"gpt-4o"` (~3x more expensive but better synthesis).

## Project Files

```
meeting-synthesizer/
├── app.py             # Streamlit UI (5 tabs)
├── pipeline.py        # OpenAI Whisper + GPT pipeline
├── live_stream.py     # WebRTC capture + live API transcription
├── reminders.py       # SQLite reminders + desktop notifications
├── requirements.txt
├── .env.example       # Template for OPENAI_API_KEY
├── .gitignore
└── README.md
```

## How to Use Each Mode

### 🔴 Live stream (the headline feature)
1. Click **START** in the WebRTC video panel → allow camera + mic
2. Click **⏺ Start recording** → timer starts
3. **Speak** → first transcript chunk appears in ~5 seconds, then continuously
4. Click **⏹ Stop & generate minutes** → full pipeline runs
5. Reminders are auto-created from any action items detected

### 🎵 / 🎥 / 📄 Upload modes
Drop a file or paste text → click Process → wait → view results in tabs.

## Troubleshooting

**"OpenAI API key missing"** — Set `OPENAI_API_KEY` in `.env` or paste in sidebar.

**"You exceeded your current quota"** — Add billing at platform.openai.com/account/billing.

**Live transcript empty after 30s** — Check that mic input is working. Look for `[live_stream]` log messages in your terminal — you should see the chunks being sent.

**WebRTC won't connect** — Try a different browser. Chrome and Firefox work best. Some corporate networks block STUN; if you're on one, the streaming won't work.

**ffmpeg not found** — Reinstall ffmpeg per Step 1, then restart the terminal.

## Notes

- First run creates `~/.meetsync/reminders.db`
- Reminders run in a background thread, check every 60 seconds
- Desktop notifications work on Windows, macOS, most Linux DEs (via `plyer`)