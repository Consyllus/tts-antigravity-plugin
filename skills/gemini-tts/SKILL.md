---
name: gemini-tts
description: "Synthesize expressive single-speaker and multi-speaker speech audio and design or remix custom voices using Gemini 3.8 Flash TTS."
---

# Gemini 3.8 Flash TTS

Generate studio-grade speech audio locally through the `tts-studio` plugin's MCP server (`tts-studio_tts`), powered exclusively by **`gemini-3.8-flash-tts`** (`v1beta` Interactions & Voices APIs).

## Quick Start & Tool Map

| Goal | MCP Tool (`tts-studio_tts`) | Notes |
| :--- | :--- | :--- |
| **Single or multi-speaker TTS** | `generate_speech` | Saves `.wav` (or `.pcm`/`.ulaw`/`.alaw`) and mirrors an inline playable `.wav` when `artifact_preview_dir` is set. |
| **Browse / search voices** | `list_voices` | Lists the 30 featured studio voices, Extended Voice Library (`GET /v1beta/voices`), and stored custom `voice_...` IDs. |
| **Create or tweak a voice** | `design_or_remix_voice` | Creates a persistent `voice_...` persona from natural language (`Voice design`) or modifies `base_voice` (`Voice remixing`), plus optional preview WAV. |
| **Remove a custom voice** | `delete_voice` | Deletes a stored `voice_...` ID (project limit: 200 stateful voices). |

## Authentication & API Key Guardrail

- **Never ask the user to paste their API key in chat**, and never search `.env` files or environment variables for keys.
- The plugin reads `GEMINI_API_KEY` exclusively from its own MCP `variables` store.
- If a tool call reports that `GEMINI_API_KEY` is not configured yet, relay the direct `[TTS Studio](customization://<dir>)` plugin settings link returned by the tool error and ask the user to click **Configure** on the `tts` MCP server to save their Google AI Studio API key (takes effect live without restarting Antigravity).

## Five Golden Rules for `gemini-3.8-flash-tts`

`gemini-3.8-flash-tts` uses the structured `v1beta` Interactions schema. Violating earlier preview habits causes stage directions to be read aloud or causes voice drift:

1. **Keep `text` strictly as a verbatim spoken transcript.**
   - Never put acting directions (`"Say cheerfully: ..."`) or speaker prefixes (`"Joe: ..."`) inside `text`—the model will read them aloud.
   - Put sustained turn-level delivery—**speaking rate/pace, emotion, tone, pitch, prosody, volume**—inside `style` (single-turn) or `turns[].style` (`speech_metadata.style`), e.g. `"speaking slowly, warm and reflective"` or `"whispered urgently"`.
2. **Use English `<angle-bracket>` tags inline for point-in-time vocal events.**
   - Place momentary pauses and human vocalizations directly inside `text` using angle brackets: `<short pause>`, `<long pause>`, `<laugh>`, `<chuckle>`, `<sigh>`, `<gasp>`, `<breath>`, `<cough>`, `<throat-clearing>`, `<whispers>`, `<yawn>`.
   - **Important:** Even when the transcript is in Chinese, Japanese, or any other non-English language, **always write inline vocal tags in English** (e.g., `"等一下…… <short pause> 你听到那个声音了吗？ <gasp>"`). Never use square brackets `[...]` for vocal tags.
3. **Use `|pipe|` segments for multi-speaker backchannels and overlap.**
   - In two-speaker dialogue, embed brief listener reactions inside the active speaker's `text` wrapped in pipes (`"下周四正式上线 |嗯，明白| 我们都准备好了吗？"` or `"Ready enough |oh really?| The last blocker cleared."`) instead of splitting tiny reactions into separate turns.
4. **Keep permanent persona traits out of `style`.**
   - Do **not** put age, gender, accent changes, or meta-instructions like `"maintain identical timbre"` / `"do not switch speaker"` inside `style`—extra meta-text increases voice drift.
   - Instead, pick a matching voice via `list_voices` or create a persistent `voice_...` persona upfront with `design_or_remix_voice`, then keep per-turn `style` empty or short (2–5 words).
5. **Understand native vs. stitched multi-speaker synthesis.**
   - `POST /v1beta/interactions` natively supports up to **2 speakers using prebuilt voices** in a single request.
   - When `speakers` has **3+ speakers** or uses any custom **`voice_...` / `voicekey_...`** IDs, `generate_speech` automatically synthesizes each turn as raw 24 kHz 16-bit PCM (`audio/l16`) and concatenates them seamlessly into a single `.wav` file. Ensure every item in `turns` specifies `speaker` matching an entry in `speakers`.

## Inline Chat Audio Playback (Default Behavior)

Always render a clickable native audio player directly inside your chat response whenever you synthesize speech:

1. **Save or mirror to `<Artifact Directory Path>`**: Antigravity's chat media sandbox only renders `![...]()` inline audio players from the current conversation's `<Artifact Directory Path>` (`<appDataDir>/brain/<conversation-id>`). Paths outside that folder (such as workspace directories) fail with `Preview unavailable`.
   - **With a workspace output file**: Pass `output_path` pointing to the user's workspace (e.g., `C:/path/to/workspace/speech.wav`) **and** pass `artifact_preview_dir` set to your `<Artifact Directory Path>` so `generate_speech` automatically mirrors a playable `.wav` copy there (zero shell `cp`/`Copy-Item` commands needed).
   - **Quick chat-only playback** (when the user does not need a workspace file): Pass `<Artifact Directory Path>/speech.wav` directly as `output_path`.
2. **Embed in your chat reply with `![Title](...)`**: Place the Markdown media embed on its own line using **forward slashes** and the **bare absolute path** (no `file:///` scheme inside `![...]()`):
   ```markdown
   ![语音标题](C:/Users/<user>/.gemini/antigravity/brain/<conversation-id>/speech.wav)
   ```
   Also include `[speech.wav](file:///C:/path/to/workspace/speech.wav)` when saved to the workspace.
3. **Keep it lightweight by default**: Always default to this native `![...]()` inline player. Only build a custom `<agent-embed>` HTML player if the user explicitly asks for custom interactive controls (such as waveform scrubbing or synchronized bilingual subtitles).

## Progressive Reference Manuals

Read the bundled reference files whenever you need exact parameter schemas, filter options, voice selection, or vocal tags:

- **[references/api-schema.md](references/api-schema.md)**: Complete official specification for `gemini-3.8-flash-tts`, MCP tool input schemas, `POST /v1beta/interactions` & `/v1beta/voices` payloads, audio encodings (`audio/wav`, `audio/l16`, `audio/mulaw`, `audio/alaw`), sample rates, token limits, and 130+ supported languages.
- **[references/voices-and-tags.md](references/voices-and-tags.md)**: All **30 Prebuilt Studio Voices** with tonal profiles, Extended Voice Library filter recipes, all **35 Official Inline Vocal Tags**, pacing/emphasis/backchannel patterns, and Voice Design & Voice Remixing prompting guides.

## Workflow Checklist

1. **Choose the right voice**: Default to a fitting prebuilt voice (e.g., `Kore`, `Puck`, `Aoede`, `Charon`, `Sulafat`, `Zephyr`) or check [references/voices-and-tags.md](references/voices-and-tags.md). Call `list_voices` if the user wants a specific regional accent/language persona, or `design_or_remix_voice` for a custom character.
2. **Structure the script**: Separate verbatim `text` (with optional English `<...>` tags and `|...|` backchannels) from `style` (`speech_metadata.style`). If emotion or pace changes mid-monologue, split into multiple `turns` with the same `voice` and distinct `style` strings.
3. **Synthesize & embed inline**: Call `generate_speech` with an **absolute `output_path`** and **`artifact_preview_dir`** set to `<Artifact Directory Path>`. Copy the returned `![...](...)` native inline player snippet directly into your chat reply so the user can click Play immediately in the conversation.
