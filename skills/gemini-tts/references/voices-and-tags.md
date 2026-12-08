# Gemini 3.8 Flash TTS — Voices, Vocal Tags & Expressive Prompting Guide

Complete catalog of the 30 prebuilt studio voices, all 35 official inline vocal tags, multi-speaker backchannel syntax, and acting/persona best practices for `gemini-3.8-flash-tts`.

---

## 1. All 30 Prebuilt Studio Voices

Pass any `Voice Name` directly in `voice` (single-speaker) or `speakers[].voice` (multi-speaker). All 30 voices are multilingual and adapt automatically to the input transcript language (including Mandarin Chinese, Cantonese, English, Japanese, etc.):

| Voice Name | Official Character | Suggested Use Cases |
| :--- | :--- | :--- |
| **`Zephyr`** | Bright | Energetic product demos, upbeat explainers, welcoming intros |
| **`Puck`** | Upbeat | Lively podcast host, tech commentary, conversational banter |
| **`Charon`** | Informative | Documentary narration, news briefings, technical tutorials |
| **`Kore`** | Firm | Confident default voice, authoritative announcements, clear briefings |
| **`Fenrir`** | Excitable | Dynamic storytelling, gaming/sports hype, high-energy dialogue |
| **`Leda`** | Youthful | Bright conversational assistant, campus/lifestyle content |
| **`Orus`** | Firm | Grounded business presentations, structured instructional guides |
| **`Aoede`** | Breezy | Relaxed lifestyle narration, effortless conversational speech |
| **`Callirrhoe`** | Easy-going | Casual co-host, friendly everyday dialogue, approachable guides |
| **`Autonoe`** | Bright | Crisp announcements, cheerful onboarding walkthroughs |
| **`Enceladus`** | Breathy | Intimate storytelling, soft atmospheric narration, late-night radio |
| **`Iapetus`** | Clear | High-intelligibility educational lectures, clean voiceovers |
| **`Umbriel`** | Easy-going | Laid-back commentary, conversational Q&A |
| **`Algieba`** | Smooth | Polished commercials, refined audiobook narration |
| **`Despina`** | Smooth | Silky, flowing narration, calm guided explanations |
| **`Erinome`** | Clear | Articulate readings, precise terminology & documentation |
| **`Algenib`** | Gravelly | Textured character acting, gritty dramatic narration |
| **`Rasalgethi`** | Informative | Analytical summaries, research & financial briefings |
| **`Laomedeia`** | Upbeat | Positive, engaging hosting, social video voiceovers |
| **`Achernar`** | Soft | Gentle bedtime/meditation narration, tender dialogue |
| **`Alnilam`** | Firm | Decisive leadership tone, formal statements |
| **`Schedar`** | Even | Balanced, neutral baseline for long-form reading |
| **`Gacrux`** | Mature | Seasoned narrator, authoritative historical/literary audiobooks |
| **`Pulcherrima`** | Forward | Direct, projecting presence, clear stage-like delivery |
| **`Achird`** | Friendly | Warm customer-facing messages, approachable tutorials |
| **`Zubenelgenubi`** | Casual | Unscripted-feeling chat, natural everyday banter |
| **`Vindemiatrix`** | Gentle | Empathetic support, calm storytelling, soothing explanations |
| **`Sadachbia`** | Lively | Animated dialogue, expressive character scenes |
| **`Sadaltager`** | Knowledgeable | Deep-dive podcast expert, academic or science communication |
| **`Sulafat`** | Warm | Rich, inviting long-form audiobook & essay narration |

---

## 2. All 35 Official Inline Vocal Burst & Pause Tags

Embed these tags **directly inside `text` at the exact word position** where the sound or pause should occur.

> **Language Rule:** Always write inline tags in **English with angle brackets (`<...>`)**, even when `text` is in Chinese or another non-English language. Avoid non-vocal sound-effect tags (like `<applause>` or `<door slam>`).

### Pauses & Timing
- `<short pause>` — Brief beat or natural hesitation at an exact spot
- `<long pause>` — Dramatic or reflective silence before continuing

### Breathing & Subtle Effort
- `<breath>` — Natural audible inhale before or between phrases
- `<heavy breath>` — Deep or winded breath
- `<exhales>` — Audible exhale
- `<pant>` — Out-of-breath panting
- `<yawn>` — Tired yawn

### Laughter & Joy
- `<laugh>` / `<laughter>` — Full natural laugh
- `<chuckle>` / `<chuckles>` — Warm, quiet chuckle
- `<giggle>` — Light giggle
- `<snicker>` — Wry or mischievous snicker
- `<cackle>` — Sharp theatrical cackle
- `<cheer>` — Excited cheer

### Sighs, Relief & Frustration
- `<sigh>` / `<sighs>` — Resigned, wistful, or reflective sigh
- `<phew>` — Audible relief
- `<pff>` — Dismissive puff of air
- `<groan>` — Frustrated or weary groan
- `<grunt>` — Short physical or annoyed grunt
- `<argh>` — Exasperated outburst
- `<tsk>` — Disapproving tongue-click

### Surprise, Distress & Intensity
- `<gasp>` — Sudden intake of breath in surprise or shock
- `<cry>` — Crying vocalization
- `<sob>` — Emotional sob
- `<whimper>` — Quiet fearful or sad whimper
- `<scream>` — Loud scream
- `<shriek>` — High-pitched shriek
- `<shout>` — Raised-voice shout
- `<growl>` / `<grr>` — Low growl
- `<hiss>` — Sharp hiss
- `<moan>` — Weary or pained moan

### Throat, Coughs & Whispering
- `<cough>` — Brief cough
- `<throat-clearing>` — Clearing throat (`"呃 <throat-clearing> 我们继续刚才的话题……"`)
- `<sneeze>` — Sneeze
- `<snort>` — Surprised or amused snort
- `<whispers>` / `<whispering>` — Momentary inline drop to a whisper *(for whispering an entire sentence/turn, set `style: "whispered"` instead)*

---

## 3. Controlling Pace, Prosody, Pitch & Emphasis

### 3.1 Three Levels of Pacing Control
1. **Micro-rhythm (Punctuation):** Commas (`,`), dashes (`--` / `——`), and ellipses (`...` / `……`) create natural conversational hesitation.
2. **Exact silence (`<...>` tags):** Insert `<short pause>` or `<long pause>` where a deliberate beat is needed.
3. **Turn-wide speaking rate (`style`):** Put rate directions in `speech_metadata.style`:
   - Slow: `"speaking slowly"`, `"slow, measured audiobook pace"`
   - Fast: `"speaking rapidly"`, `"brisk, energetic news anchor pace"`

### 3.2 Prosody, Pitch & Emotion (`style` Examples)
Keep `style` concise (2–6 words) and focused on **how** this turn is delivered:
- `"warm and friendly"`
- `"calm, reflective, low energy"`
- `"high pitch, cheerful and excited inflection"`
- `"whispered urgently"`
- `"out of breath"`
- `"monotone and flat"`
- `"sarcastic and dry"`
- `"muttering, then reassuring"`

*Tip:* If emotion or speaking rate shifts mid-paragraph, split the script into two items in `turns` (with the same voice) and give each turn its own `style`.

### 3.3 Word-Level Stress (Emphasis)
- For Latin scripts: CAPITALIZE stressed words (`"This is a VERY important point!"`).
- For Chinese / CJK scripts: Combine punctuation, conversational particles, and `<short pause>` before key words (`"注意，这一点—— <short pause> 非常关键！"`).

---

## 4. Multi-Speaker Backchannels & Overlapping Speech (`|...|`)

In native 2-speaker dialogue, wrap brief listener reactions in pipe characters (`|...|`) inside the active speaker's `text`. The second speaker voices the piped segment concurrently/interleaved without breaking turn flow:

- **Listener backchannels:**
  - Turn 1 (`Host`): `"所以我们定在周四正式发版 |嗯哼| 核心链路都测过了吗？"`
  - Turn 2 (`Lead`): `"今天早上最后一个阻塞问题已经清掉了 |太好了！| 现在随时可以发。"`
- **Simultaneous chorus / overlap:**
  - Turn 1 (`A`): `"我们数到三一起喊 |好| 准备好了吗？"`
  - Turn 2 (`B`): `"一、二、三！ |生日快乐！| 生日快乐！"`

---

## 5. Voice Design, Remixing & Stability Best Practices

1. **Test plain TTS (`style: ""`) first:** `gemini-3.8-flash-tts` infers natural prosody directly from conversational text and punctuation. Add short `style` strings only when you want a deliberate adjustment.
2. **Write authentic spoken transcripts:** Include natural spoken phrasing and light disfluencies (`"嗯……其实我觉得这个问题很有意思"`) when aiming for realistic podcast/conversational delivery.
3. **Put permanent traits in `design_or_remix_voice`, never in `style`:**
   - **Good `design_or_remix_voice` prompt:** *"A warm, articulate Mandarin podcast host in her early 30s with a clear northern standard accent and relaxed, confident studio presence."*
   - **Good `design_or_remix_voice` remix (`base_voice: "Puck"`):** *"Make the voice sound slightly deeper and more grounded, with calm documentary narration pacing."*
   - **Bad `style` (causes voice drift):** Putting multi-sentence `"Audio Profile / Director's Notes"` paragraphs, age/gender changes, or meta-commands like `"keep the exact same voice as the last turn"` inside `style`.
