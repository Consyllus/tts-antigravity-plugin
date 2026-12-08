# TTS Studio (`tts-antigravity-plugin`)

<p>
  <a href="https://antigravity.google"><img src="https://img.shields.io/badge/Google_Antigravity-Plugin-4285F4?style=flat-square" alt="Google Antigravity Plugin" height="20" /></a>
  <a href="https://github.com/Consyllus/tts-antigravity-plugin/blob/main/LICENSE"><img src="https://img.shields.io/badge/License-MIT-CB4B16?style=flat-square" alt="License: MIT" height="20" /></a>
</p>

English | [简体中文](./README.zh-CN.md)

A **Google Antigravity** plugin for expressive single-speaker and multi-speaker speech synthesis, custom voice design & remixing, inline chat audio playback, and visual request auditing — currently powered by **`gemini-3.8-flash-tts`** (`v1beta` Interactions & Voices APIs).

## Prerequisites

- **Python 3.10+** available in your `PATH` as `python` (pure standard library — no `pip install` needed; cross-platform `python3` / Node.js support is planned).
- A **Google AI Studio API key** with access to `gemini-3.8-flash-tts`.

## Quick Install

### One-Command Install (Recommended)

```bash
agy plugin install https://github.com/Consyllus/tts-antigravity-plugin
```

### Manual Clone to Global Plugins Directory

**Windows (PowerShell)**
```powershell
git clone https://github.com/Consyllus/tts-antigravity-plugin.git "$HOME\.gemini\config\plugins\tts-studio"
```

**macOS / Linux**
```bash
git clone https://github.com/Consyllus/tts-antigravity-plugin.git ~/.gemini/config/plugins/tts-studio
```

## Setup (API Key Configuration)

1. Open **Customizations → Plugins → TTS Studio** in Antigravity.
2. Click **Configure** on the `tts` MCP server.
3. Paste your Google AI Studio API key into **`GEMINI_API_KEY`** and save (takes effect live without restarting Antigravity).

> Your API key is stored locally in Antigravity's MCP configuration store — never paste API keys into chat or commit them to workspace files.

## Included Capabilities

- **Skill (`gemini-tts`)**: Structured prompting best practices, all 30 prebuilt studio voices, all 35 official inline vocal tags (`<short pause>`, `<laugh>`, `<sigh>`, etc.), `|pipe|` multi-speaker backchannels, and complete `v1beta` schema references.
- **MCP Server (`tts-studio_tts`)**: Pure Python 3 standard-library stdio MCP server with automatic hot-reload for `server/tts_handler.py` and `server/ui/audit_app.html`:
  - `generate_speech`: Single-speaker, native 2-speaker, and auto-stitched multi-turn (3+ speakers or custom `voice_...` / `voicekey_...` IDs) synthesis to `.wav`, `.pcm` (`audio/l16`), `audio/mulaw`, or `audio/alaw`, with automatic inline chat player mirroring.
  - `list_voices`: Query the 30 featured studio voices, Extended Voice Library, and stored project voices (`GET /v1beta/voices`).
  - `design_or_remix_voice`: Create a persistent custom `voice_...` from natural language or remix an existing voice (`POST /v1beta/voices`), with optional WAV preview.
  - `delete_voice`: Delete a stored custom `voice_...` (`DELETE /v1beta/voices/{voice_id}`).
  - `open_tts_audit`: Open or refresh the read-only **Gemini TTS Audit** side pane (`aux_pane`) or global sidebar view.
- **TTS Audit UI**: Self-contained read-only MCP App for audio playback, voice & synthesis-mode verification, turn-by-turn `speech_metadata.style` & inline `<tag>` / `|backchannel|` inspection, prompt-hygiene lint warnings, and raw JSON API request payload inspection.

## License

- **Organization**: [Consyllus](https://consyllus.com)
- **Author**: FalsenJing
- **License**: [MIT](./LICENSE)
