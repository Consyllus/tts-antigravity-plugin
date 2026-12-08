# Gemini 3.8 Flash TTS — Official API & Tool Parameter Reference

Authoritative reference distilled from the official Google AI Studio / Gemini API documentation (`/docs/speech-generation`, `/docs/models/gemini-3.8-flash-tts`, `/docs/voice-design`, `/docs/voice-remixing`, `/docs/voice-replication`).

---

## 1. Model Specifications (`gemini-3.8-flash-tts`)

| Property | Value |
| :--- | :--- |
| **Locked Model ID** | `gemini-3.8-flash-tts` |
| **Required API Version** | `v1beta` (`https://generativelanguage.googleapis.com/v1beta/...`) |
| **Supported Modalities** | **Input:** Text only · **Output:** Audio only |
| **Input Token Limit** | `8,192` tokens |
| **Output Token Limit** | `16,384` tokens (~25 audio tokens per second of audio, up to ~10.9 minutes per call) |
| **Language Detection** | Automatic across **130+ languages** (see Section 6) |
| **Unsupported Features** | Thinking, Function calling, Search/Maps grounding, Code execution, Context caching, URL context, Structured JSON output, Live API |
| **Watermarking** | All synthesized audio includes an imperceptible SynthID watermark |

---

## 2. Plugin MCP Tools Schema (`tts-studio_tts`)

Note: The plugin locks `model` to `"gemini-3.8-flash-tts"` internally; `model` is intentionally omitted from all tool inputs.

### 2.1 `generate_speech`

Synthesizes single-speaker or multi-speaker audio using `gemini-3.8-flash-tts`.

| Parameter | Type | Required | Default | Description |
| :--- | :--- | :---: | :--- | :--- |
| `output_path` | `string` | **Yes** | — | **Absolute** output file path (e.g., `C:/Users/.../workspace/narration.wav` or `~/Desktop/narration.wav`). Relative paths are rejected because the global MCP server runs outside the workspace; parent folders are created automatically. |
| `text` | `string` | Cond. | — | Single-turn verbatim transcript (supports `<short pause>`, `<laugh>`, etc.). Required if `turns` is omitted. |
| `voice` | `string` | No | `"Kore"` | Voice identifier for single-speaker mode: any of the 30 prebuilt studio voices, an Extended Voice Library ID, a stored `voice_...` ID, or a stateless `voicekey_...` key. |
| `style` | `string` | No | `""` | Single-turn sustained delivery instruction mapped to `speech_metadata.style` (speaking rate, emotion, tone, pitch, prosody, volume). |
| `turns` | `array<object>` | Cond. | — | Multi-turn dialogue or multi-section script. Each item: `{"text": string, "speaker"?: string, "style"?: string}`. Required if `text` is omitted. |
| `speakers` | `array<object>` | No | — | Multi-speaker voice mapping: `[{"speaker": "Joe", "voice": "Puck"}, {"speaker": "Jane", "voice": "Kore"}]`. Every `turns[].speaker` must match a `speaker` name here. |
| `mime_type` | `string` | No | `"audio/wav"` | Output audio format: `"audio/wav"` (complete RIFF WAV), `"audio/l16"` (raw headerless 16-bit PCM), `"audio/mulaw"` (G.711 μ-law), or `"audio/alaw"` (G.711 A-law). |
| `sample_rate` | `integer` | No | `24000` | Output sample rate in Hz (e.g., `24000`, `16000`, `8000`). |
| `artifact_preview_dir` | `string` | No | — | Optional **absolute** path to the conversation's `<Artifact Directory Path>` (`<appDataDir>/brain/<conversation-id>`). Automatically writes a playable `.wav` copy there and returns a ready-to-paste `![Audio](...)` inline chat player snippet. |
| `extra_generation_config` | `object` | No | `{}` | Optional pass-through dictionary merged into `generation_config` for future/experimental API fields (`speech_config` is managed automatically unless explicitly overridden). |

**Multi-Speaker Execution Modes in `generate_speech`:**
1. **Single-Speaker (`speakers` omitted):** Sends `generation_config.speech_config = [{"voice": voice}]`. Multiple `turns` (without `speaker`) allow shifting `style` across paragraphs while preserving a single voice in one unary call.
2. **Native Multi-Speaker (`1–2` speakers, all prebuilt voices):** Sends a single `POST /v1beta/interactions` request with `generation_config.speech_config = {"speakers": [...]}`. Supports `|backchannel|` overlap tags.
3. **Auto-Stitched Multi-Turn (`3+` speakers OR any custom `voice_...` / `voicekey_...` speaker):** Because the upstream Interactions API limits single-request `speech_config.speakers` to at most 2 prebuilt voices, the plugin automatically synthesizes each turn individually using raw 16-bit PCM (`audio/l16` at `sample_rate`), concatenates the PCM frames seamlessly, and writes a valid RIFF `.wav` container (when `mime_type == "audio/wav"`).

---

### 2.2 `list_voices`

Queries `GET https://generativelanguage.googleapis.com/v1beta/voices` (plus featured studio voices) to browse prebuilt, Extended Voice Library, and custom project voices.

- **Filter logic:** Multiple values inside a single list parameter combine with **`OR`**; distinct filter parameters combine with **`AND`**. Custom stored project voices appear first (newest first), followed by matching catalog voices.

| Parameter | Type | REST Query Key | Description |
| :--- | :--- | :--- | :--- |
| `language_code` | `array<string>` | `language_code` | BCP-47 language tag(s), case-insensitive exact match (e.g., `["zh-CN", "cmn-CN"]`, `["en-US", "en-GB"]`). |
| `region_code` | `array<string>` | `region_code` | ISO 3166-1 alpha-2 or UN M.49 region code(s) (e.g., `["CN", "TW", "US", "GB"]`). |
| `accent` | `array<string>` | `accent` | Regional accent descriptor(s) (e.g., `["American", "British"]`). |
| `gender` | `array<string>` | `gender` | Perceived gender presentation: `"female"`, `"male"`, or `"neutral"`. |
| `pitch` | `array<string>` | `pitch` | Vocal pitch classification: `"low"`, `"medium"`, or `"high"`. |
| `persona` | `array<string>` | `persona` | Archetype / persona tags (e.g., `["Warm, Friendly"]`, `["Narrator"]`). |
| `contexts` | `array<string>` | `context` | Optimal usage domain (e.g., `["Audiobook", "Conversational", "News"]`). *(Note: REST query key is singular `context`.)* |
| `type` | `array<string>` | `type` | Voice source filter: `"prebuilt"`, `"prompted"` (Voice Design & Remixing), or `"replicated"`. |
| `search` | `string` | `search` | Case-insensitive substring match against `display_name` and `description`. |
| `page_size` | `integer` | `page_size` | Max voices per page (`1`–`1000`, default `50`). |
| `page_token` | `string` | `page_token` | Pagination token from `next_page_token`. |
| `include_featured_prebuilt` | `boolean` | *(local)* | Include the quick summary of the 30 featured studio voices (default `true` when no filters are set). |

---

### 2.3 `design_or_remix_voice`

Creates a persistent custom `voice_...` persona via `POST https://generativelanguage.googleapis.com/v1beta/voices` (`store: true`, `type: "prompted"`, `model: "gemini-3.8-flash-tts"`).

| Parameter | Type | Required | Description |
| :--- | :--- | :---: | :--- |
| `prompt` | `string` | **Yes** | Natural-language vocal description (for new Voice Design) OR relative modification instruction (when `base_voice` is provided for Voice Remixing). |
| `base_voice` | `string` | No | Omit to design from scratch. Provide a prebuilt voice name (e.g. `"Puck"`), Extended Voice Library ID, or existing `voice_...` ID to remix it into a new independent `voice_...`. |
| `display_name` | `string` | No | Human-readable label for the stored voice (e.g., `"Warm Mandarin Tech Host"`). |
| `gender` | `string` | No | `"female"`, `"male"`, or `"neutral"`. |
| `language_code` | `string` | No | Primary BCP-47 language tag (e.g., `"zh-CN"`, `"en-US"`, `"en-GB"`, `"ja-JP"`). |
| `preview_output_path` | `string` | No | Optional **absolute** `.wav` path to save the `sample_audio` (24 kHz WAV) preview returned by `CreateVoice` (defaults to `${PLUGIN_DATA}/previews/<voice_id>.wav`). |

**Custom Voice Quotas & Retention (TTL):**
- **Project Limit:** Up to **200 stateful voices (`voice_...`) per project** (shared across `prompted` and `replicated` voices).
- **Sliding Retention (TTL):** **1 year from last active use**. Every synthesis call or remix using that `voice_...` resets the 1-year timer. Unused voices expire after 1 year.

---

### 2.4 `delete_voice`

Deletes a stored custom `voice_...` resource via `DELETE https://generativelanguage.googleapis.com/v1beta/voices/{voice_id}`.

| Parameter | Type | Required | Description |
| :--- | :--- | :---: | :--- |
| `voice_id` | `string` | **Yes** | Stored voice identifier starting with `voice_...`. |

---

## 3. Underlying Official REST Payloads (`v1beta`)

### 3.1 Single-Speaker `POST /v1beta/interactions`

```json
{
  "model": "gemini-3.8-flash-tts",
  "input": [
    {
      "type": "user_input",
      "content": [
        {
          "type": "text",
          "text": "Have a wonderful day!",
          "annotations": [
            {
              "type": "speech_metadata",
              "style": "cheerful and friendly"
            }
          ]
        }
      ]
    }
  ],
  "response_format": {
    "type": "audio",
    "mime_type": "audio/wav",
    "sample_rate": 24000
  },
  "generation_config": {
    "speech_config": [
      { "voice": "Kore" }
    ]
  }
}
```

- **Unary Response Extraction:** Base64 audio bytes live in the last audio block of `steps[]`:
  `[.steps[] | select(.type=="model_output") | .content[] | select(.type=="audio")] | last | .data`

### 3.2 Multi-Speaker `POST /v1beta/interactions`

Notice `speech_config` is an **object** `{"speakers": [...]}` (not an array), and **every** `content` block **must** set `annotations[].speaker`:

```json
{
  "model": "gemini-3.8-flash-tts",
  "input": [
    {
      "type": "user_input",
      "content": [
        {
          "type": "text",
          "text": "Wait... <short pause> look under that fallen log!",
          "annotations": [
            {
              "type": "speech_metadata",
              "speaker": "Dr. Anya",
              "style": "whispered urgently"
            }
          ]
        },
        {
          "type": "text",
          "text": "<gasp> No way! <laugh> We found it!",
          "annotations": [
            {
              "type": "speech_metadata",
              "speaker": "Liam",
              "style": "warm and enthusiastic"
            }
          ]
        }
      ]
    }
  ],
  "response_format": {
    "type": "audio"
  },
  "generation_config": {
    "speech_config": {
      "speakers": [
        { "speaker": "Dr. Anya", "voice": "Kore" },
        { "speaker": "Liam", "voice": "Puck" }
      ]
    }
  }
}
```

### 3.3 Audio Output Formats (`response_format`)

| `mime_type` | Default Mode | Format Specification |
| :--- | :--- | :--- |
| `"audio/wav"` | **Unary (`stream: false`)** | Complete WAV file with 44-byte RIFF header (24 kHz default, mono, 16-bit signed little-endian PCM). Write decoded bytes directly to `.wav`—do **not** double-wrap in a WAV header. |
| `"audio/l16"` | **Streaming (`stream: true`)** | Headerless raw 16-bit signed little-endian linear PCM (mono). Ideal for streaming or multi-turn concatenation before wrapping in a single RIFF header. |
| `"audio/mulaw"` | Optional | G.711 μ-law companded audio (commonly 8,000 Hz telephony in North America & Japan). |
| `"audio/alaw"` | Optional | G.711 A-law companded audio (commonly 8,000 Hz telephony in Europe & international). |

---

## 4. Official Voice Creation Schemas (`POST /v1beta/voices`)

### 4.1 Voice Design (`type: "prompted"`, from scratch)
```json
{
  "store": true,
  "voice": {
    "model": "gemini-3.8-flash-tts",
    "type": "prompted",
    "display_name": "Warm British Astronomer",
    "gender": "male",
    "language_code": "en-GB",
    "prompted": {
      "input": "A warm, thoughtful astronomer in his late 60s with a gentle British accent, speaking with quiet wonder."
    }
  }
}
```

### 4.2 Voice Remixing (`type: "prompted"` + `base_voice`)
```json
{
  "store": true,
  "voice": {
    "model": "gemini-3.8-flash-tts",
    "type": "prompted",
    "prompted": {
      "base_voice": "Puck",
      "input": "Make the voice sound slightly older and more grounded, with measured audiobook narration pacing."
    }
  }
}
```

### 4.3 Voice Replication (`type: "replicated"`, reference specification)
Requires Paid Tier 1+ Gemini API project and two authentic human recordings (24 kHz mono 16-bit WAV recommended, no SynthID/C2PA watermarks) from the same adult speaker: `source_audio` (10–30s clean speech) and `consent_audio` (reciting the mandatory consent statement). `store: true` returns persistent `voice_...` (1-year sliding TTL); `store: false` returns encrypted stateless `voicekey_...` (fixed 7-day TTL). Easiest to record interactively at `https://aistudio.google.com/generate-speech` and use the resulting `voice_...` ID directly in `generate_speech`.

---

## 5. Official Supported Languages (`gemini-3.8-flash-tts` — 130+ Languages)

`gemini-3.8-flash-tts` automatically detects the script/language of `text`. Supported languages include:

Acehnese (Arab script), Afrikaans, Akan, Amharic, Armenian, Assamese, Awadhi, Balinese, Bangla, Banjar (Arab & Latn scripts), Bashkir, Basque, Belarusian, Bemba, Bhojpuri, Bosnian, Buginese, Bulgarian, Burmese, **Cantonese**, Catalan, Cebuano, Central Kurdish, Chhattisgarhi, **Chinese (Hans / Simplified script)**, **Chinese (Hant / Traditional script)**, Crimean Tatar, Croatian, Czech, Danish, Dutch, Dyula, Dzongkha, Egyptian Arabic, **English**, Estonian, Filipino, Finnish, **French**, Galician, Ganda, Georgian, **German**, Greek, Guarani, Gujarati, Haitian Creole, Halh Mongolian, Hausa, Hebrew, **Hindi**, Hungarian, Icelandic, Igbo, Iloko, Indonesian, Iranian Persian, **Italian**, **Japanese**, Javanese, Kabyle, Kamba, Kannada, Kashmiri (Arab & Deva scripts), Kazakh, Khmer, Kikuyu, Kinyarwanda, Kongo, **Korean**, Kyrgyz, Lao, Latgalian, Lingala, Lithuanian, Luxembourgish, Macedonian, Magahi, Maithili, Malayalam, Maltese, Manipuri, Marathi, Minangkabau (Arab & Latn scripts), Mizo, Nepali, Nigerian Fulfulde, North Azerbaijani, Northern Sotho, Northern Uzbek, Norwegian Bokmål, Norwegian Nynorsk, Nyanja, Occitan, Odia, Pangasinan, Persian (Afghanistan), Polish, **Portuguese**, Punjabi, Romanian, **Russian**, Santali, Serbian, Sindhi, Sinhala, Slovak, Slovenian, Somali, South Azerbaijani, Southern Pashto, Southern Sotho, **Spanish**, **Standard Arabic (Arab & Latn scripts)**, Standard Latvian, Standard Malay, Swahili, Swati, Swedish, Tajik, Tamil, Telugu, **Thai**, Tigrinya, Tosk Albanian, **Turkish**, Uyghur, **Vietnamese**.
