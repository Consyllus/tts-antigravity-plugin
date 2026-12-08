"""Gemini 3.8 Flash TTS handler — pure Python 3 standard library.

Hot-reloaded automatically by mcp_server.py whenever this file changes.
All API calls are strictly locked to model "gemini-3.8-flash-tts" on v1beta.
"""

from __future__ import annotations

import base64
import copy
import datetime
import io
import json
import os
import re
import struct
import tempfile
import urllib.error
import urllib.parse
import urllib.request
import uuid
import wave
from pathlib import Path
from typing import Any

# Locked model constant — never exposed in tool schemas and never overridable.
MODEL_ID = "gemini-3.8-flash-tts"
API_VERSION = "v1beta"
DEFAULT_API_BASE = "https://generativelanguage.googleapis.com/v1beta"
UI_RESOURCE_URI = "ui://gemini-tts/audit.html"

MAX_AUDIT_RECORDS = 50
MAX_INLINE_AUDIO_BYTES = 8 * 1024 * 1024  # 8 MiB playback cap

ALLOWED_MIME_TYPES = ("audio/wav", "audio/l16", "audio/mulaw", "audio/alaw")
ALLOWED_GENDERS = ("female", "male", "neutral")

FEATURED_PREBUILT_VOICES: list[dict[str, str]] = [
    {"voice": "Zephyr", "character": "Bright", "use_cases": "Energetic product demos, upbeat explainers, welcoming intros"},
    {"voice": "Puck", "character": "Upbeat", "use_cases": "Lively podcast host, tech commentary, conversational banter"},
    {"voice": "Charon", "character": "Informative", "use_cases": "Documentary narration, news briefings, technical tutorials"},
    {"voice": "Kore", "character": "Firm", "use_cases": "Confident default voice, authoritative announcements, clear briefings"},
    {"voice": "Fenrir", "character": "Excitable", "use_cases": "Dynamic storytelling, gaming/sports hype, high-energy dialogue"},
    {"voice": "Leda", "character": "Youthful", "use_cases": "Bright conversational assistant, campus/lifestyle content"},
    {"voice": "Orus", "character": "Firm", "use_cases": "Grounded business presentations, structured instructional guides"},
    {"voice": "Aoede", "character": "Breezy", "use_cases": "Relaxed lifestyle narration, effortless conversational speech"},
    {"voice": "Callirrhoe", "character": "Easy-going", "use_cases": "Casual co-host, friendly everyday dialogue, approachable guides"},
    {"voice": "Autonoe", "character": "Bright", "use_cases": "Crisp announcements, cheerful onboarding walkthroughs"},
    {"voice": "Enceladus", "character": "Breathy", "use_cases": "Intimate storytelling, soft atmospheric narration, late-night radio"},
    {"voice": "Iapetus", "character": "Clear", "use_cases": "High-intelligibility educational lectures, clean voiceovers"},
    {"voice": "Umbriel", "character": "Easy-going", "use_cases": "Laid-back commentary, conversational Q&A"},
    {"voice": "Algieba", "character": "Smooth", "use_cases": "Polished commercials, refined audiobook narration"},
    {"voice": "Despina", "character": "Smooth", "use_cases": "Silky, flowing narration, calm guided explanations"},
    {"voice": "Erinome", "character": "Clear", "use_cases": "Articulate readings, precise terminology & documentation"},
    {"voice": "Algenib", "character": "Gravelly", "use_cases": "Textured character acting, gritty dramatic narration"},
    {"voice": "Rasalgethi", "character": "Informative", "use_cases": "Analytical summaries, research & financial briefings"},
    {"voice": "Laomedeia", "character": "Upbeat", "use_cases": "Positive, engaging hosting, social video voiceovers"},
    {"voice": "Achernar", "character": "Soft", "use_cases": "Gentle bedtime/meditation narration, tender dialogue"},
    {"voice": "Alnilam", "character": "Firm", "use_cases": "Decisive leadership tone, formal statements"},
    {"voice": "Schedar", "character": "Even", "use_cases": "Balanced, neutral baseline for long-form reading"},
    {"voice": "Gacrux", "character": "Mature", "use_cases": "Seasoned narrator, authoritative historical/literary audiobooks"},
    {"voice": "Pulcherrima", "character": "Forward", "use_cases": "Direct, projecting presence, clear stage-like delivery"},
    {"voice": "Achird", "character": "Friendly", "use_cases": "Warm customer-facing messages, approachable tutorials"},
    {"voice": "Zubenelgenubi", "character": "Casual", "use_cases": "Unscripted-feeling chat, natural everyday banter"},
    {"voice": "Vindemiatrix", "character": "Gentle", "use_cases": "Empathetic support, calm storytelling, soothing explanations"},
    {"voice": "Sadachbia", "character": "Lively", "use_cases": "Animated dialogue, expressive character scenes"},
    {"voice": "Sadaltager", "character": "Knowledgeable", "use_cases": "Deep-dive podcast expert, academic or science communication"},
    {"voice": "Sulafat", "character": "Warm", "use_cases": "Rich, inviting long-form audiobook & essay narration"},
]

PREBUILT_VOICE_NAMES = {v["voice"].lower(): v["voice"] for v in FEATURED_PREBUILT_VOICES}

OFFICIAL_VOCAL_TAGS = {
    "short pause",
    "long pause",
    "breath",
    "heavy breath",
    "exhales",
    "pant",
    "yawn",
    "laugh",
    "laughter",
    "chuckle",
    "chuckles",
    "giggle",
    "snicker",
    "cackle",
    "cheer",
    "sigh",
    "sighs",
    "phew",
    "pff",
    "groan",
    "grunt",
    "argh",
    "tsk",
    "gasp",
    "cry",
    "sob",
    "whimper",
    "scream",
    "shriek",
    "shout",
    "growl",
    "grr",
    "hiss",
    "moan",
    "cough",
    "throat-clearing",
    "sneeze",
    "snort",
    "whispers",
    "whispering",
}

def _get_plugin_dir_name() -> str:
    root = os.environ.get("GEMINI_TTS_PLUGIN_ROOT", "").strip()
    if root and "${" not in root:
        name = Path(root).name
        if name:
            return name
    return Path(__file__).resolve().parent.parent.name or "tts-studio"


API_KEY_MISSING_MESSAGE = (
    f"GEMINI_API_KEY is not configured yet. Open [TTS Studio](customization://{_get_plugin_dir_name()}), "
    "click **Configure** on the `tts` MCP server, and save your Google AI Studio API key "
    "(takes effect live without restarting Antigravity)."
)


# ---------------------------------------------------------------------------
# Environment & Persistence Helpers
# ---------------------------------------------------------------------------


def get_api_base() -> str:
    base = os.environ.get("GEMINI_TTS_API_BASE", "").strip()
    if base:
        return base.rstrip("/")
    return DEFAULT_API_BASE


def get_api_key() -> str | None:
    key = os.environ.get("GEMINI_API_KEY", "").strip()
    if not key or "${" in key:
        return None
    return key


def get_plugin_data_dir() -> Path:
    raw = os.environ.get("GEMINI_TTS_PLUGIN_DATA", "").strip()
    if not raw or "${" in raw:
        data_dir = Path.home() / ".gemini" / "antigravity" / "plugin_data" / _get_plugin_dir_name()
    else:
        data_dir = Path(raw).expanduser()
    data_dir.mkdir(parents=True, exist_ok=True)
    return data_dir


def get_audit_history_path() -> Path:
    return get_plugin_data_dir() / "audit_history.json"


def _utc_now_iso() -> str:
    return datetime.datetime.now(datetime.timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def load_audit_history() -> list[dict[str, Any]]:
    path = get_audit_history_path()
    if not path.exists():
        return []
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        if isinstance(data, list):
            return [item for item in data if isinstance(item, dict)]
        if isinstance(data, dict) and isinstance(data.get("records"), list):
            return [item for item in data["records"] if isinstance(item, dict)]
    except Exception:
        return []
    return []


def save_audit_history(records: list[dict[str, Any]]) -> None:
    path = get_audit_history_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    trimmed = records[:MAX_AUDIT_RECORDS]
    payload = json.dumps(trimmed, ensure_ascii=False, indent=2)
    fd, tmp_name = tempfile.mkstemp(prefix="audit_", suffix=".tmp", dir=str(path.parent))
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            fh.write(payload)
            fh.flush()
            os.fsync(fh.fileno())
        os.replace(tmp_name, path)
    finally:
        if os.path.exists(tmp_name):
            try:
                os.remove(tmp_name)
            except OSError:
                pass


def append_audit_record(record: dict[str, Any]) -> list[dict[str, Any]]:
    records = load_audit_history()
    records.insert(0, record)
    records = records[:MAX_AUDIT_RECORDS]
    save_audit_history(records)
    return records


# ---------------------------------------------------------------------------
# Voice Classification, Prompt Hygiene Linter & Audio Utilities
# ---------------------------------------------------------------------------


def is_custom_voice_id(voice: str) -> bool:
    v = (voice or "").strip()
    return v.startswith("voice_") or v.startswith("voicekey_")


def classify_voice(voice: str) -> str:
    v = (voice or "").strip()
    if v.startswith("voice_"):
        return "custom_stored"
    if v.startswith("voicekey_"):
        return "custom_stateless"
    if v.lower() in PREBUILT_VOICE_NAMES:
        return "prebuilt_studio"
    return "extended_library"


def analyze_turn(text: str, style: str = "", speaker: str | None = None) -> dict[str, Any]:
    """Extract inline vocal tags, pipe backchannels, and prompt-hygiene lint warnings."""
    warnings: list[str] = []

    # 1. Angle-bracket inline vocal tags
    inline_tags: list[dict[str, Any]] = []
    for match in re.finditer(r"<([^<>]{1,48})>", text):
        raw_tag = match.group(1).strip()
        norm = raw_tag.lower()
        is_official = norm in OFFICIAL_VOCAL_TAGS
        inline_tags.append({"raw": f"<{raw_tag}>", "name": raw_tag, "official": is_official})
        if any(ord(ch) > 127 for ch in raw_tag):
            warnings.append(
                f"检测到非英文内联标签 <{raw_tag}>：内联人声标签请一律使用英文（如 <short pause>、<laugh>）。"
            )
        elif not is_official:
            warnings.append(
                f"未识别的内联标签 <{raw_tag}>：不在 35 个官方人声标签列表中（请避免使用音效类标签如 <applause>）。"
            )

    # 2. Pipe backchannels
    backchannels: list[str] = [m.group(1) for m in re.finditer(r"\|([^|\n]{1,120})\|", text)]

    # 3. Square-bracket tag misuse: [laugh], [short pause], [sigh], etc.
    for match in re.finditer(r"\[([^\[\]\n]{1,36})\]", text):
        inner = match.group(1).strip()
        # Ignore pure citation numbers like [1]
        if inner and not inner.isdigit():
            warnings.append(
                f"text 中检测到方括号标签 [{inner}]：内联人声标签请改用英文尖括号（<{inner.lower()}>）。"
            )

    # 4. Speaker prefix inside text: "Speaker A: ...", "Joe: ..."
    speaker_prefix_re = re.compile(
        r"(?m)^\s*(?:Speaker\s*[A-Za-z0-9_-]+|说话人\s*[A-Za-z0-9一二三四五]+|[A-Z][a-zA-Z0-9._-]{1,18})\s*[:：]\s+\S"
    )
    if speaker_prefix_re.search(text):
        warnings.append(
            "text 中疑似包含说话人前缀（如 'Speaker A:'）：请将角色标识移至 turns[].speaker 与 speakers[]，以免被直接朗读出来。"
        )

    # 5. Acting / stage directions inside text: "Say cheerfully: ..."
    stage_dir_re = re.compile(
        r"(?i)^\s*(?:say|speak|read|whisper|narrate|deliver|tone|style)\s+[^.!?\n]{1,40}[:：]\s*\S"
    )
    cn_stage_dir_re = re.compile(r"^\s*(?:用[^。！？\n]{1,20}(?:语气|声音|语速)说|[^。！？\n]{1,8}地说)\s*[:：]\s*\S")
    if stage_dir_re.search(text) or cn_stage_dir_re.search(text):
        warnings.append(
            "text 中疑似包含舞台表演指示（如 'Say cheerfully:' 或 '用欢快语气说：'）：请移至 speech_metadata.style，以免被直接朗读出来。"
        )

    # 6. Style hygiene checks
    style_clean = (style or "").strip()
    if style_clean:
        if len(style_clean) > 140:
            warnings.append(
                "speech_metadata.style 过长（>140 字符）：建议精简为短语，固定人设特征请改用 design_or_remix_voice 创建。"
            )
        meta_re = re.compile(
            r"(?i)\b(?:maintain\s+identical|do\s+not\s+switch\s+speaker|keep\s+the\s+(?:exact\s+)?same\s+voice|audio\s+profile|director'?s\s+notes)\b"
        )
        if meta_re.search(style_clean):
            warnings.append(
                "speech_metadata.style 中检测到维持音色类元指令：此类描述反而容易引发音色漂移，建议移除。"
            )

    return {
        "speaker": speaker or None,
        "style": style_clean,
        "text": text,
        "inline_tags": inline_tags,
        "backchannels": backchannels,
        "lint_warnings": warnings,
    }


def pcm16_to_wav_bytes(pcm_bytes: bytes, sample_rate: int = 24000, channels: int = 1) -> bytes:
    buf = io.BytesIO()
    with wave.open(buf, "wb") as wf:
        wf.setnchannels(channels)
        wf.setsampwidth(2)
        wf.setframerate(sample_rate)
        wf.writeframes(pcm_bytes)
    return buf.getvalue()


def extract_pcm16_from_maybe_wav(raw_bytes: bytes) -> bytes:
    """If raw_bytes is a RIFF WAV container, strip header and return PCM frames."""
    if len(raw_bytes) >= 12 and raw_bytes[:4] == b"RIFF" and raw_bytes[8:12] == b"WAVE":
        try:
            with wave.open(io.BytesIO(raw_bytes), "rb") as wf:
                return wf.readframes(wf.getnframes())
        except Exception:
            pass
    return raw_bytes


def _mulaw_byte_to_pcm16(u_val: int) -> int:
    u_val = (~u_val) & 0xFF
    sign = u_val & 0x80
    exponent = (u_val >> 4) & 0x07
    mantissa = u_val & 0x0F
    sample = ((mantissa << 3) + 0x84) << exponent
    sample -= 0x84
    return -sample if sign else sample


def _alaw_byte_to_pcm16(a_val: int) -> int:
    a_val ^= 0x55
    sign = a_val & 0x80
    exponent = (a_val & 0x70) >> 4
    mantissa = a_val & 0x0F
    if exponent == 0:
        sample = (mantissa << 4) + 8
    else:
        sample = ((mantissa << 4) + 0x108) << (exponent - 1)
    return -sample if sign else sample


_MULAW_TABLE = [_mulaw_byte_to_pcm16(i) for i in range(256)]
_ALAW_TABLE = [_alaw_byte_to_pcm16(i) for i in range(256)]


def g711_to_wav_bytes(raw_bytes: bytes, encoding: str, sample_rate: int = 8000) -> bytes:
    table = _MULAW_TABLE if encoding == "audio/mulaw" else _ALAW_TABLE
    pcm = struct.pack(f"<{len(raw_bytes)}h", *(table[b] for b in raw_bytes))
    return pcm16_to_wav_bytes(pcm, sample_rate=sample_rate, channels=1)


def inspect_audio_metrics(audio_bytes: bytes, mime_type: str, sample_rate: int) -> dict[str, Any]:
    size = len(audio_bytes)
    actual_sr = sample_rate
    duration: float | None = None

    if len(audio_bytes) >= 12 and audio_bytes[:4] == b"RIFF" and audio_bytes[8:12] == b"WAVE":
        try:
            with wave.open(io.BytesIO(audio_bytes), "rb") as wf:
                actual_sr = wf.getframerate()
                nframes = wf.getnframes()
                duration = round(nframes / float(actual_sr), 3) if actual_sr else None
        except Exception:
            pass
    elif mime_type == "audio/l16" and sample_rate > 0:
        duration = round(size / float(sample_rate * 2), 3)
    elif mime_type in ("audio/mulaw", "audio/alaw") and sample_rate > 0:
        duration = round(size / float(sample_rate), 3)

    return {
        "file_size_bytes": size,
        "sample_rate": actual_sr,
        "duration_seconds": duration,
    }


def _extract_audio_b64_from_interaction(resp: dict[str, Any]) -> str | None:
    """Extract base64 audio from Gemini Interactions API response."""
    audio_blocks: list[str] = []

    steps = resp.get("steps")
    if isinstance(steps, list):
        for step in steps:
            if isinstance(step, dict) and step.get("type") == "model_output":
                content = step.get("content")
                if isinstance(content, list):
                    for block in content:
                        if isinstance(block, dict) and block.get("type") == "audio" and isinstance(block.get("data"), str):
                            audio_blocks.append(block["data"])
    if audio_blocks:
        return audio_blocks[-1]

    # Fallback: outputs list
    outputs = resp.get("outputs")
    if isinstance(outputs, list):
        for item in outputs:
            if isinstance(item, dict) and item.get("type") == "audio" and isinstance(item.get("data"), str):
                audio_blocks.append(item["data"])
    if audio_blocks:
        return audio_blocks[-1]

    # Fallback: top-level output_audio.data
    output_audio = resp.get("output_audio")
    if isinstance(output_audio, dict) and isinstance(output_audio.get("data"), str):
        return output_audio["data"]

    return None


# ---------------------------------------------------------------------------
# HTTP Client (Stdlib urllib, never leaks API key)
# ---------------------------------------------------------------------------


class GeminiApiError(RuntimeError):
    def __init__(self, status: int | None, message: str, detail: Any = None):
        super().__init__(message)
        self.status = status
        self.detail = detail


def _http_json_request(
    method: str,
    path: str,
    api_key: str,
    body: dict[str, Any] | None = None,
    query_pairs: list[tuple[str, str]] | None = None,
    timeout: int = 180,
) -> dict[str, Any]:
    url = f"{get_api_base()}/{path.lstrip('/')}"
    if query_pairs:
        url = f"{url}?{urllib.parse.urlencode(query_pairs, doseq=True)}"

    headers = {
        "x-goog-api-key": api_key,
        "Accept": "application/json",
        "User-Agent": "antigravity-tts-studio-plugin/1.0.0",
    }
    data_bytes: bytes | None = None
    if body is not None:
        data_bytes = json.dumps(body, ensure_ascii=False).encode("utf-8")
        headers["Content-Type"] = "application/json; charset=utf-8"

    req = urllib.request.Request(url, data=data_bytes, headers=headers, method=method.upper())
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            raw = resp.read().decode("utf-8", errors="replace")
            if not raw.strip():
                return {}
            return json.loads(raw)
    except urllib.error.HTTPError as exc:
        err_text = ""
        try:
            err_text = exc.read().decode("utf-8", errors="replace")
        except Exception:
            pass
        # Redact any accidental reflection of api_key
        if api_key and api_key in err_text:
            err_text = err_text.replace(api_key, "[REDACTED]")
        detail: Any = None
        msg = f"HTTP {exc.code} from Gemini TTS API ({method.upper()} /{path.lstrip('/')})"
        if err_text:
            try:
                parsed = json.loads(err_text)
                detail = parsed
                api_msg = parsed.get("error", {}).get("message") if isinstance(parsed, dict) else None
                if api_msg:
                    msg = f"{msg}: {api_msg}"
                else:
                    msg = f"{msg}: {err_text[:400]}"
            except Exception:
                msg = f"{msg}: {err_text[:400]}"
        raise GeminiApiError(exc.code, msg, detail=detail) from None
    except urllib.error.URLError as exc:
        reason = str(exc.reason)
        if api_key and api_key in reason:
            reason = reason.replace(api_key, "[REDACTED]")
        raise GeminiApiError(None, f"Network error calling Gemini TTS API: {reason}") from None


# ---------------------------------------------------------------------------
# MCP Tool Definitions
# ---------------------------------------------------------------------------


def get_tools() -> list[dict[str, Any]]:
    """Return MCP tool definitions. `model` is intentionally locked and excluded."""
    return [
        {
            "name": "generate_speech",
            "title": "Generate Speech (Gemini 3.8 Flash TTS)",
            "description": (
                "Synthesize expressive single-speaker or multi-speaker speech audio using "
                "gemini-3.8-flash-tts (v1beta Interactions API) and write audio to output_path."
            ),
            "inputSchema": {
                "type": "object",
                "properties": {
                    "output_path": {
                        "type": "string",
                        "description": "Absolute path required. Output audio file path in the user's active workspace (e.g., 'C:/workspace/narration.wav' or '/workspace/narration.wav'). Relative paths are rejected. Parent directories are created automatically.",
                    },
                    "text": {
                        "type": "string",
                        "description": "Single-turn verbatim spoken transcript (supports English <vocal tags> like <short pause>, <laugh>). Required if turns is omitted.",
                    },
                    "voice": {
                        "type": "string",
                        "default": "Kore",
                        "description": "Single-speaker voice identifier: prebuilt studio voice (default 'Kore'), Extended Voice Library ID, stored voice_..., or stateless voicekey_....",
                    },
                    "style": {
                        "type": "string",
                        "default": "",
                        "description": "Single-turn sustained delivery instruction mapped to speech_metadata.style (pace, emotion, tone, pitch, prosody, volume).",
                    },
                    "turns": {
                        "type": "array",
                        "description": "Multi-turn dialogue or multi-section script. Required if text is omitted.",
                        "items": {
                            "type": "object",
                            "properties": {
                                "text": {
                                    "type": "string",
                                    "description": "Verbatim spoken transcript for this turn (supports <tags> and |pipe backchannels|).",
                                },
                                "speaker": {
                                    "type": "string",
                                    "description": "Speaker name matching an entry in speakers (required in multi-speaker mode).",
                                },
                                "style": {
                                    "type": "string",
                                    "description": "Turn-level delivery style mapped to speech_metadata.style.",
                                },
                            },
                            "required": ["text"],
                        },
                    },
                    "speakers": {
                        "type": "array",
                        "description": "Multi-speaker voice mapping. 1-2 prebuilt speakers use native multi-speaker; 3+ speakers or custom voice_.../voicekey_... auto-stitch PCM turns seamlessly.",
                        "items": {
                            "type": "object",
                            "properties": {
                                "speaker": {"type": "string", "description": "Speaker name referenced in turns[].speaker."},
                                "voice": {"type": "string", "description": "Voice identifier assigned to this speaker."},
                            },
                            "required": ["speaker", "voice"],
                        },
                    },
                    "mime_type": {
                        "type": "string",
                        "enum": list(ALLOWED_MIME_TYPES),
                        "default": "audio/wav",
                        "description": "Output audio encoding: audio/wav (default), audio/l16 (raw 16-bit PCM), audio/mulaw, or audio/alaw.",
                    },
                    "sample_rate": {
                        "type": "integer",
                        "default": 24000,
                        "minimum": 8000,
                        "maximum": 48000,
                        "description": "Output sample rate in Hz (default 24000).",
                    },
                    "artifact_preview_dir": {
                        "type": "string",
                        "description": "Optional absolute path to the current conversation's <Artifact Directory Path> (<appDataDir>/brain/<conversation-id>). Automatically mirrors a playable .wav copy there and returns a ready-to-paste ![Audio](...) native inline chat player snippet.",
                    },
                    "extra_generation_config": {
                        "type": "object",
                        "description": "Optional pass-through dictionary merged into generation_config (cannot override locked model).",
                    },
                },
                "required": ["output_path"],
            },
        },
        {
            "name": "list_voices",
            "title": "List Gemini TTS Voices",
            "description": (
                "Browse the 30 featured studio voices, Extended Voice Library, and stored custom project voices "
                "via GET /v1beta/voices."
            ),
            "inputSchema": {
                "type": "object",
                "properties": {
                    "language_code": {
                        "type": "array",
                        "items": {"type": "string"},
                        "description": "BCP-47 language tag(s), e.g. ['zh-CN', 'en-US'].",
                    },
                    "region_code": {
                        "type": "array",
                        "items": {"type": "string"},
                        "description": "ISO 3166-1 alpha-2 or UN M.49 region code(s), e.g. ['CN', 'US', 'GB'].",
                    },
                    "accent": {
                        "type": "array",
                        "items": {"type": "string"},
                        "description": "Regional accent descriptor(s), e.g. ['American', 'British'].",
                    },
                    "gender": {
                        "type": "array",
                        "items": {"type": "string"},
                        "description": "Gender presentation filter: 'female', 'male', or 'neutral'.",
                    },
                    "pitch": {
                        "type": "array",
                        "items": {"type": "string"},
                        "description": "Vocal pitch classification: 'low', 'medium', or 'high'.",
                    },
                    "persona": {
                        "type": "array",
                        "items": {"type": "string"},
                        "description": "Persona / archetype tag(s), e.g. ['Narrator'].",
                    },
                    "contexts": {
                        "type": "array",
                        "items": {"type": "string"},
                        "description": "Optimal usage domain(s), e.g. ['Audiobook', 'Conversational']. Mapped to REST 'context' query param.",
                    },
                    "type": {
                        "type": "array",
                        "items": {"type": "string"},
                        "description": "Voice source filter: 'prebuilt', 'prompted', or 'replicated'.",
                    },
                    "search": {
                        "type": "string",
                        "description": "Case-insensitive substring search against display_name and description.",
                    },
                    "page_size": {
                        "type": "integer",
                        "default": 50,
                        "minimum": 1,
                        "maximum": 1000,
                        "description": "Maximum voices per page (1-1000, default 50).",
                    },
                    "page_token": {
                        "type": "string",
                        "description": "Pagination token returned from a previous list_voices call.",
                    },
                    "include_featured_prebuilt": {
                        "type": "boolean",
                        "description": "Include the 30 featured studio voices summary (defaults to true when no filters are set).",
                    },
                },
            },
        },
        {
            "name": "design_or_remix_voice",
            "title": "Design or Remix Custom Voice",
            "description": (
                "Create a persistent custom voice_... persona from natural language (Voice Design) "
                "or modify an existing voice via base_voice (Voice Remixing) on gemini-3.8-flash-tts."
            ),
            "inputSchema": {
                "type": "object",
                "properties": {
                    "prompt": {
                        "type": "string",
                        "description": "Vocal persona description (Voice Design) or relative modification instruction (when base_voice is set).",
                    },
                    "base_voice": {
                        "type": "string",
                        "description": "Optional prebuilt voice, Extended Voice Library ID, or existing voice_... ID to remix.",
                    },
                    "display_name": {
                        "type": "string",
                        "description": "Human-readable label for the stored custom voice.",
                    },
                    "gender": {
                        "type": "string",
                        "enum": list(ALLOWED_GENDERS),
                        "description": "Perceived gender presentation: 'female', 'male', or 'neutral'.",
                    },
                    "language_code": {
                        "type": "string",
                        "description": "Primary BCP-47 language tag (e.g., 'zh-CN', 'en-US', 'en-GB').",
                    },
                    "preview_output_path": {
                        "type": "string",
                        "description": "Optional absolute path required when provided. Saves the CreateVoice sample_audio preview .wav into the user's active workspace. Relative paths are rejected.",
                    },
                },
                "required": ["prompt"],
            },
        },
        {
            "name": "delete_voice",
            "title": "Delete Custom Voice",
            "description": "Delete a stored custom voice_... resource via DELETE /v1beta/voices/{voice_id}.",
            "inputSchema": {
                "type": "object",
                "properties": {
                    "voice_id": {
                        "type": "string",
                        "description": "Stored custom voice identifier starting with 'voice_...'.",
                    },
                },
                "required": ["voice_id"],
            },
        },
        {
            "name": "open_tts_audit",
            "title": "Gemini TTS Audit",
            "description": (
                "Open or refresh the read-only Gemini TTS Audit inspector side pane to audition audio "
                "and inspect voices, speech_metadata styles, inline vocal tags, lint warnings, and raw JSON payloads."
            ),
            "inputSchema": {
                "type": "object",
                "properties": {
                    "record_id": {
                        "type": "string",
                        "description": "Optional audit record ID to select on open.",
                    },
                    "limit": {
                        "type": "integer",
                        "default": 20,
                        "minimum": 1,
                        "maximum": 50,
                        "description": "Maximum number of recent audit entries to load (default 20).",
                    },
                },
            },
            "_meta": {
                "ui": {
                    "resourceUri": UI_RESOURCE_URI,
                    "visibility": ["app"],
                },
                "com.google.antigravity/ui": {
                    "entrypoints": [
                        {"type": "aux_pane", "title": "Gemini TTS 参数审计"},
                        {"type": "global", "title": "Gemini TTS 参数审计"},
                    ]
                },
            },
        },
        {
            "name": "app_check_audit_head",
            "title": "Check Audit Head (App Only)",
            "description": "Internal lightweight app-only head check for live side-pane synchronization.",
            "inputSchema": {
                "type": "object",
                "properties": {},
            },
            "_meta": {
                "ui": {"visibility": ["app"]},
            },
        },
        {
            "name": "app_get_audit_history",
            "title": "Fetch Audit History (App Only)",
            "description": "Internal app-only tool to load recent Gemini TTS audit entries.",
            "inputSchema": {
                "type": "object",
                "properties": {
                    "limit": {"type": "integer", "default": 20, "minimum": 1, "maximum": 50},
                    "record_id": {"type": "string"},
                },
            },
            "_meta": {
                "ui": {"visibility": ["app"]},
            },
        },
        {
            "name": "app_get_audio_data",
            "title": "Fetch Audio Data for Audition (App Only)",
            "description": "Internal app-only tool to stream saved audio bytes for playback in the Gemini TTS Audit UI.",
            "inputSchema": {
                "type": "object",
                "properties": {
                    "record_id": {"type": "string"},
                },
                "required": ["record_id"],
            },
            "_meta": {
                "ui": {"visibility": ["app"]},
            },
        },
    ]


# ---------------------------------------------------------------------------
# Tool Implementations
# ---------------------------------------------------------------------------


def _build_audit_view_payload(
    records: list[dict[str, Any]],
    selected_record_id: str | None = None,
    limit: int = 20,
) -> dict[str, Any]:
    safe_limit = max(1, min(int(limit or 20), MAX_AUDIT_RECORDS))
    sliced = records[:safe_limit]
    chosen = selected_record_id
    if chosen and not any(r.get("id") == chosen for r in sliced):
        # If requested record exists outside slice, prepend it
        matched = next((r for r in records if r.get("id") == chosen), None)
        if matched is not None:
            sliced = [matched] + [r for r in sliced if r.get("id") != chosen][: safe_limit - 1]
        else:
            chosen = sliced[0]["id"] if sliced else None
    elif not chosen and sliced:
        chosen = sliced[0]["id"]

    return {
        "view": "audit",
        "model": MODEL_ID,
        "api_version": API_VERSION,
        "api_key_configured": get_api_key() is not None,
        "selected_record_id": chosen,
        "total_records": len(records),
        "records": sliced,
    }


def _ok_result(text: str, structured: dict[str, Any] | None = None) -> dict[str, Any]:
    res: dict[str, Any] = {
        "content": [{"type": "text", "text": text}],
    }
    if structured is not None:
        res["structuredContent"] = structured
    return res


def _err_result(text: str, structured: dict[str, Any] | None = None) -> dict[str, Any]:
    res: dict[str, Any] = {
        "content": [{"type": "text", "text": text}],
        "isError": True,
    }
    if structured is not None:
        res["structuredContent"] = structured
    return res


def _handle_generate_speech(args: dict[str, Any]) -> dict[str, Any]:
    output_path_raw = args.get("output_path")
    if not isinstance(output_path_raw, str) or not output_path_raw.strip():
        return _err_result("Invalid arguments: 'output_path' is required and must be a non-empty absolute file path.")

    expanded_out = Path(output_path_raw.strip()).expanduser()
    if not expanded_out.is_absolute():
        return _err_result(
            f"Invalid arguments: 'output_path' must be an absolute file path in the user's active workspace "
            f"(received relative path '{output_path_raw.strip()}'). Global plugin MCP servers run with cwd set to "
            f"the plugin install directory, so relative paths are rejected."
        )
    out_path = expanded_out.resolve()

    artifact_preview_dir: Path | None = None
    artifact_preview_raw = args.get("artifact_preview_dir")
    if isinstance(artifact_preview_raw, str) and artifact_preview_raw.strip():
        expanded_art = Path(artifact_preview_raw.strip()).expanduser()
        if not expanded_art.is_absolute():
            return _err_result(
                f"Invalid arguments: 'artifact_preview_dir' must be an absolute directory path "
                f"(received relative path '{artifact_preview_raw.strip()}')."
            )
        artifact_preview_dir = expanded_art.resolve()

    mime_type = str(args.get("mime_type") or "audio/wav").strip().lower()
    if mime_type not in ALLOWED_MIME_TYPES:
        return _err_result(f"Unsupported mime_type '{mime_type}'. Allowed values: {', '.join(ALLOWED_MIME_TYPES)}.")

    try:
        sample_rate = int(args.get("sample_rate") if args.get("sample_rate") is not None else 24000)
    except (TypeError, ValueError):
        return _err_result("Invalid arguments: 'sample_rate' must be an integer (e.g., 24000).")
    if sample_rate < 8000 or sample_rate > 48000:
        return _err_result("Invalid arguments: 'sample_rate' must be between 8000 and 48000 Hz.")

    raw_text = args.get("text")
    raw_turns = args.get("turns")
    raw_speakers = args.get("speakers")
    single_voice = str(args.get("voice") or "Kore").strip() or "Kore"
    single_style = str(args.get("style") or "").strip()

    extra_cfg_raw = args.get("extra_generation_config")
    if extra_cfg_raw is None:
        extra_cfg: dict[str, Any] = {}
    elif isinstance(extra_cfg_raw, dict):
        extra_cfg = copy.deepcopy(extra_cfg_raw)
        extra_cfg.pop("model", None)  # Strictly enforce locked model
    else:
        return _err_result("Invalid arguments: 'extra_generation_config' must be a JSON object.")

    # Normalize turns
    normalized_turns: list[dict[str, str]] = []
    if raw_turns is not None:
        if not isinstance(raw_turns, list) or len(raw_turns) == 0:
            return _err_result("Invalid arguments: 'turns' must be a non-empty array of turn objects.")
        for idx, item in enumerate(raw_turns):
            if not isinstance(item, dict) or not isinstance(item.get("text"), str) or not item["text"].strip():
                return _err_result(f"Invalid arguments: turns[{idx}].text must be a non-empty string.")
            normalized_turns.append(
                {
                    "text": item["text"],
                    "speaker": str(item.get("speaker") or "").strip(),
                    "style": str(item.get("style") or "").strip(),
                }
            )
    elif isinstance(raw_text, str) and raw_text.strip():
        normalized_turns.append({"text": raw_text, "speaker": "", "style": single_style})
    else:
        return _err_result("Invalid arguments: provide either 'text' or a non-empty 'turns' array.")

    # Normalize speakers
    speakers_list: list[dict[str, str]] = []
    speaker_map: dict[str, str] = {}
    if raw_speakers is not None:
        if not isinstance(raw_speakers, list) or len(raw_speakers) == 0:
            return _err_result("Invalid arguments: 'speakers' must be a non-empty array of {speaker, voice} objects.")
        for idx, sp in enumerate(raw_speakers):
            if not isinstance(sp, dict):
                return _err_result(f"Invalid arguments: speakers[{idx}] must be an object.")
            sp_name = str(sp.get("speaker") or "").strip()
            sp_voice = str(sp.get("voice") or "").strip()
            if not sp_name or not sp_voice:
                return _err_result(f"Invalid arguments: speakers[{idx}] requires non-empty 'speaker' and 'voice'.")
            if sp_name in speaker_map:
                return _err_result(f"Invalid arguments: duplicate speaker name '{sp_name}' in speakers[].")
            speaker_map[sp_name] = sp_voice
            speakers_list.append(
                {
                    "speaker": sp_name,
                    "voice": sp_voice,
                    "voice_kind": classify_voice(sp_voice),
                }
            )
        # If single text turn was passed with 1 speaker, bind automatically; otherwise validate every turn
        if len(speakers_list) == 1 and len(normalized_turns) == 1 and not normalized_turns[0]["speaker"]:
            normalized_turns[0]["speaker"] = speakers_list[0]["speaker"]
        for idx, t in enumerate(normalized_turns):
            if not t["speaker"]:
                return _err_result(
                    f"Invalid arguments: turns[{idx}].speaker is required when 'speakers' is provided."
                )
            if t["speaker"] not in speaker_map:
                return _err_result(
                    f"Invalid arguments: turns[{idx}].speaker '{t['speaker']}' is not listed in speakers[] ({', '.join(speaker_map.keys())})."
                )

    # Determine synthesis mode
    if not speakers_list:
        synthesis_mode = "single_speaker"
        voice_entries = [{"speaker": None, "voice": single_voice, "voice_kind": classify_voice(single_voice)}]
    else:
        has_custom = any(is_custom_voice_id(sp["voice"]) for sp in speakers_list)
        if len(speakers_list) <= 2 and not has_custom:
            synthesis_mode = "native_multi_speaker"
        else:
            synthesis_mode = "stitched_pcm_multi_turn"
        voice_entries = speakers_list

    if synthesis_mode == "stitched_pcm_multi_turn" and mime_type not in ("audio/wav", "audio/l16"):
        return _err_result(
            f"Stitched multi-turn synthesis (3+ speakers or custom voice_.../voicekey_...) supports "
            f"'audio/wav' or 'audio/l16', not '{mime_type}'."
        )

    # Check API key before external call
    api_key = get_api_key()
    if not api_key:
        return _err_result(API_KEY_MISSING_MESSAGE)

    # Analyze turns for audit & prompt hygiene warnings
    analyzed_turns = [
        analyze_turn(t["text"], style=t["style"], speaker=t["speaker"] or None) for t in normalized_turns
    ]
    all_lint_warnings: list[str] = []
    for idx, at in enumerate(analyzed_turns):
        for w in at["lint_warnings"]:
            all_lint_warnings.append(f"第 {idx + 1} 轮：{w}")

    # Build sanitized API request payload(s)
    request_payload_for_audit: dict[str, Any]
    single_or_native_payload: dict[str, Any] | None = None
    stitched_payloads: list[dict[str, Any]] = []

    if synthesis_mode == "single_speaker":
        content_blocks = []
        for t in normalized_turns:
            block: dict[str, Any] = {"type": "text", "text": t["text"]}
            if t["style"]:
                block["annotations"] = [{"type": "speech_metadata", "style": t["style"]}]
            content_blocks.append(block)
        gen_cfg = copy.deepcopy(extra_cfg)
        if "speech_config" not in gen_cfg:
            gen_cfg["speech_config"] = [{"voice": single_voice}]
        single_or_native_payload = {
            "model": MODEL_ID,
            "input": [{"type": "user_input", "content": content_blocks}],
            "response_format": {
                "type": "audio",
                "mime_type": mime_type,
                "sample_rate": sample_rate,
            },
            "generation_config": gen_cfg,
        }
        request_payload_for_audit = single_or_native_payload

    elif synthesis_mode == "native_multi_speaker":
        content_blocks = []
        for t in normalized_turns:
            ann: dict[str, Any] = {"type": "speech_metadata", "speaker": t["speaker"]}
            if t["style"]:
                ann["style"] = t["style"]
            content_blocks.append({"type": "text", "text": t["text"], "annotations": [ann]})
        gen_cfg = copy.deepcopy(extra_cfg)
        if "speech_config" not in gen_cfg:
            gen_cfg["speech_config"] = {
                "speakers": [{"speaker": s["speaker"], "voice": s["voice"]} for s in speakers_list]
            }
        single_or_native_payload = {
            "model": MODEL_ID,
            "input": [{"type": "user_input", "content": content_blocks}],
            "response_format": {
                "type": "audio",
                "mime_type": mime_type,
                "sample_rate": sample_rate,
            },
            "generation_config": gen_cfg,
        }
        request_payload_for_audit = single_or_native_payload

    else:  # stitched_pcm_multi_turn
        for t in normalized_turns:
            sp_voice = speaker_map[t["speaker"]]
            block = {"type": "text", "text": t["text"]}
            if t["style"]:
                block["annotations"] = [{"type": "speech_metadata", "style": t["style"]}]
            gen_cfg = copy.deepcopy(extra_cfg)
            gen_cfg["speech_config"] = [{"voice": sp_voice}]
            stitched_payloads.append(
                {
                    "model": MODEL_ID,
                    "input": [{"type": "user_input", "content": [block]}],
                    "response_format": {
                        "type": "audio",
                        "mime_type": "audio/l16",
                        "sample_rate": sample_rate,
                    },
                    "generation_config": gen_cfg,
                }
            )
        request_payload_for_audit = {
            "stitched_mode": True,
            "reason": (
                "3+ speakers" if len(speakers_list) >= 3 else "custom voice_.../voicekey_... in multi-speaker script"
            ),
            "target_mime_type": mime_type,
            "sample_rate": sample_rate,
            "turn_count": len(stitched_payloads),
            "turn_requests": stitched_payloads,
        }

    record_id = f"tts_{uuid.uuid4().hex[:12]}"
    timestamp = _utc_now_iso()

    try:
        if synthesis_mode in ("single_speaker", "native_multi_speaker"):
            assert single_or_native_payload is not None
            resp = _http_json_request("POST", "interactions", api_key, body=single_or_native_payload)
            audio_b64 = _extract_audio_b64_from_interaction(resp)
            if not audio_b64:
                raise GeminiApiError(
                    None,
                    f"No audio block found in Gemini Interactions response (keys: {list(resp.keys())}).",
                )
            audio_bytes = base64.b64decode(audio_b64)
        else:
            pcm_chunks: list[bytes] = []
            for idx, turn_payload in enumerate(stitched_payloads):
                resp = _http_json_request("POST", "interactions", api_key, body=turn_payload)
                audio_b64 = _extract_audio_b64_from_interaction(resp)
                if not audio_b64:
                    raise GeminiApiError(
                        None,
                        f"No audio block found in Gemini Interactions response for stitched turn {idx + 1}.",
                    )
                raw_turn = base64.b64decode(audio_b64)
                pcm_chunks.append(extract_pcm16_from_maybe_wav(raw_turn))
            combined_pcm = b"".join(pcm_chunks)
            if mime_type == "audio/wav":
                audio_bytes = pcm16_to_wav_bytes(combined_pcm, sample_rate=sample_rate, channels=1)
            else:
                audio_bytes = combined_pcm

        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_bytes(audio_bytes)
        metrics = inspect_audio_metrics(audio_bytes, mime_type, sample_rate)

        inline_preview_path: Path | None = None
        if artifact_preview_dir is not None:
            artifact_preview_dir.mkdir(parents=True, exist_ok=True)
            safe_stem = re.sub(r"[^A-Za-z0-9_.-]+", "_", out_path.stem).strip("_") or record_id
            candidate_preview = (artifact_preview_dir / f"{safe_stem}.wav").resolve()
            if candidate_preview == out_path and mime_type == "audio/wav":
                inline_preview_path = out_path
            else:
                if mime_type == "audio/l16":
                    preview_wav = pcm16_to_wav_bytes(audio_bytes, sample_rate=sample_rate, channels=1)
                elif mime_type in ("audio/mulaw", "audio/alaw"):
                    preview_wav = g711_to_wav_bytes(audio_bytes, mime_type, sample_rate=sample_rate)
                else:
                    preview_wav = audio_bytes
                candidate_preview.write_bytes(preview_wav)
                inline_preview_path = candidate_preview
        elif "brain" in {p.lower() for p in out_path.parts} and mime_type == "audio/wav":
            inline_preview_path = out_path

        record: dict[str, Any] = {
            "id": record_id,
            "timestamp": timestamp,
            "tool": "generate_speech",
            "status": "success",
            "synthesis_mode": synthesis_mode,
            "model": MODEL_ID,
            "api_version": API_VERSION,
            "endpoint": f"/{API_VERSION}/interactions",
            "output_path": str(out_path),
            "file_size_bytes": metrics["file_size_bytes"],
            "duration_seconds": metrics["duration_seconds"],
            "sample_rate": metrics["sample_rate"],
            "mime_type": mime_type,
            "voice": single_voice if synthesis_mode == "single_speaker" else None,
            "speakers": voice_entries,
            "turns": analyzed_turns,
            "lint_warnings": all_lint_warnings,
            "request_payload": request_payload_for_audit,
            "error": None,
        }
        append_audit_record(record)

        dur_str = f"{metrics['duration_seconds']:.2f}s" if metrics["duration_seconds"] is not None else "unknown duration"
        voice_summary = (
            single_voice
            if synthesis_mode == "single_speaker"
            else ", ".join(f"{s['speaker']}={s['voice']}" for s in speakers_list)
        )
        msg_lines = [
            f"Synthesized audio saved to `{out_path}` ({mime_type}, {metrics['sample_rate']} Hz, {dur_str}, {voice_summary}).",
        ]
        if inline_preview_path is not None:
            posix_preview = inline_preview_path.as_posix()
            msg_lines.append(f"Inline Chat Player Markdown: `![Audio]({posix_preview})`")

        return _ok_result("\n".join(msg_lines))

    except GeminiApiError as exc:
        err_record: dict[str, Any] = {
            "id": record_id,
            "timestamp": timestamp,
            "tool": "generate_speech",
            "status": "error",
            "synthesis_mode": synthesis_mode,
            "model": MODEL_ID,
            "api_version": API_VERSION,
            "endpoint": f"/{API_VERSION}/interactions",
            "output_path": str(out_path),
            "file_size_bytes": 0,
            "duration_seconds": None,
            "sample_rate": sample_rate,
            "mime_type": mime_type,
            "voice": single_voice if synthesis_mode == "single_speaker" else None,
            "speakers": voice_entries,
            "turns": analyzed_turns,
            "lint_warnings": all_lint_warnings,
            "request_payload": request_payload_for_audit,
            "error": str(exc),
        }
        append_audit_record(err_record)
        return _err_result(f"generate_speech failed: {exc}")


def _handle_list_voices(args: dict[str, Any]) -> dict[str, Any]:
    list_filter_map = [
        ("language_code", "language_code"),
        ("region_code", "region_code"),
        ("accent", "accent"),
        ("gender", "gender"),
        ("pitch", "pitch"),
        ("persona", "persona"),
        ("contexts", "context"),  # REST query key is singular 'context'
        ("type", "type"),
    ]

    query_pairs: list[tuple[str, str]] = []
    has_filters = False

    for arg_key, rest_key in list_filter_map:
        val = args.get(arg_key)
        if val is None:
            continue
        if isinstance(val, str):
            val = [val]
        if not isinstance(val, list):
            return _err_result(f"Invalid arguments: '{arg_key}' must be an array of strings.")
        for item in val:
            s = str(item).strip()
            if s:
                query_pairs.append((rest_key, s))
                has_filters = True

    search = str(args.get("search") or "").strip()
    if search:
        query_pairs.append(("search", search))
        has_filters = True

    page_token = str(args.get("page_token") or "").strip()
    if page_token:
        query_pairs.append(("page_token", page_token))
        has_filters = True

    page_size_raw = args.get("page_size")
    if page_size_raw is not None:
        try:
            page_size = max(1, min(1000, int(page_size_raw)))
        except (TypeError, ValueError):
            return _err_result("Invalid arguments: 'page_size' must be an integer between 1 and 1000.")
        query_pairs.append(("page_size", str(page_size)))
    else:
        query_pairs.append(("page_size", "50"))

    include_featured = args.get("include_featured_prebuilt")
    if include_featured is None:
        include_featured = not has_filters
    else:
        include_featured = bool(include_featured)

    api_key = get_api_key()
    if not api_key:
        if include_featured:
            structured = {
                "model": MODEL_ID,
                "api_key_configured": False,
                "featured_prebuilt_voices": FEATURED_PREBUILT_VOICES,
                "voices": [],
                "next_page_token": None,
                "note": API_KEY_MISSING_MESSAGE,
            }
            lines = [
                f"Returning the 30 featured studio prebuilt voices for `{MODEL_ID}` (local catalog).",
                f"Note: {API_KEY_MISSING_MESSAGE}",
                "",
                ", ".join(f"{v['voice']} ({v['character']})" for v in FEATURED_PREBUILT_VOICES),
            ]
            return _ok_result("\n".join(lines), structured=structured)
        return _err_result(API_KEY_MISSING_MESSAGE)

    try:
        resp = _http_json_request("GET", "voices", api_key, query_pairs=query_pairs)
    except GeminiApiError as exc:
        return _err_result(f"list_voices failed: {exc}")

    voices = resp.get("voices") if isinstance(resp.get("voices"), list) else []
    next_page_token = resp.get("next_page_token") or resp.get("nextPageToken")

    structured: dict[str, Any] = {
        "model": MODEL_ID,
        "api_key_configured": True,
        "count": len(voices),
        "voices": voices,
        "next_page_token": next_page_token,
    }
    if include_featured:
        structured["featured_prebuilt_voices"] = FEATURED_PREBUILT_VOICES

    lines = [f"Found {len(voices)} voice(s) from `GET /{API_VERSION}/voices` (model `{MODEL_ID}`)."]
    if next_page_token:
        lines.append(f"Next page token: `{next_page_token}`")
    for v in voices[:25]:
        vid = v.get("id") or v.get("voice_id") or v.get("name") or "(unknown)"
        if isinstance(vid, str) and vid.startswith("voices/"):
            vid = vid.split("/", 1)[1]
        dname = v.get("display_name") or v.get("displayName") or ""
        vtype = v.get("type") or ""
        lang = v.get("language_code") or v.get("languageCode") or ""
        desc = (v.get("description") or "")[:90]
        label = f"- `{vid}`"
        if dname and dname != vid:
            label += f" ({dname})"
        meta_parts = [p for p in (vtype, lang) if p]
        if meta_parts:
            label += f" [{' · '.join(meta_parts)}]"
        if desc:
            label += f" — {desc}"
        lines.append(label)
    if len(voices) > 25:
        lines.append(f"... and {len(voices) - 25} more in structuredContent.")
    if include_featured:
        lines.append(
            f"\nIncluded {len(FEATURED_PREBUILT_VOICES)} featured prebuilt studio voices: "
            + ", ".join(v["voice"] for v in FEATURED_PREBUILT_VOICES)
        )

    return _ok_result("\n".join(lines), structured=structured)


def _handle_design_or_remix_voice(args: dict[str, Any]) -> dict[str, Any]:
    prompt = str(args.get("prompt") or "").strip()
    if not prompt:
        return _err_result("Invalid arguments: 'prompt' is required and must be a non-empty string.")

    base_voice = str(args.get("base_voice") or "").strip() or None
    display_name = str(args.get("display_name") or "").strip() or None
    gender = str(args.get("gender") or "").strip().lower() or None
    language_code = str(args.get("language_code") or "").strip() or None
    preview_output_raw = str(args.get("preview_output_path") or "").strip() or None
    preview_target_path: Path | None = None
    if preview_output_raw:
        expanded_preview = Path(preview_output_raw).expanduser()
        if not expanded_preview.is_absolute():
            return _err_result(
                f"Invalid arguments: 'preview_output_path' must be an absolute file path in the user's active workspace "
                f"(received relative path '{preview_output_raw}'). Relative paths are rejected."
            )
        preview_target_path = expanded_preview.resolve()

    if gender and gender not in ALLOWED_GENDERS:
        return _err_result(f"Invalid arguments: 'gender' must be one of {', '.join(ALLOWED_GENDERS)}.")

    api_key = get_api_key()
    if not api_key:
        return _err_result(API_KEY_MISSING_MESSAGE)

    prompted_obj: dict[str, Any] = {"input": prompt}
    if base_voice:
        prompted_obj["base_voice"] = base_voice

    voice_obj: dict[str, Any] = {
        "model": MODEL_ID,
        "type": "prompted",
        "prompted": prompted_obj,
    }
    if display_name:
        voice_obj["display_name"] = display_name
    if gender:
        voice_obj["gender"] = gender
    if language_code:
        voice_obj["language_code"] = language_code

    payload = {
        "store": True,
        "voice": voice_obj,
    }

    synthesis_mode = "voice_remix" if base_voice else "voice_design"
    record_id = f"vox_{uuid.uuid4().hex[:12]}"
    timestamp = _utc_now_iso()

    try:
        resp = _http_json_request("POST", "voices", api_key, body=payload)
        resp_voice = resp.get("voice") if isinstance(resp.get("voice"), dict) else resp
        voice_id = (
            resp_voice.get("id")
            or resp_voice.get("voice_id")
            or resp_voice.get("name")
            or resp.get("id")
            or resp.get("voice_id")
            or resp.get("name")
            or f"voice_created_{record_id}"
        )
        # Strip leading "voices/" resource prefix if returned as full resource name
        if isinstance(voice_id, str) and voice_id.startswith("voices/"):
            voice_id = voice_id.split("/", 1)[1]

        sample_audio_obj = resp.get("sample_audio") or resp_voice.get("sample_audio") or {}
        sample_b64 = sample_audio_obj.get("data") if isinstance(sample_audio_obj, dict) else None

        saved_preview_path: str | None = None
        metrics = {"file_size_bytes": 0, "sample_rate": 24000, "duration_seconds": None}
        if isinstance(sample_b64, str) and sample_b64.strip():
            audio_bytes = base64.b64decode(sample_b64)
            if preview_target_path is not None:
                target = preview_target_path
            else:
                safe_name = re.sub(r"[^A-Za-z0-9_.-]+", "_", str(voice_id))[:64]
                target = get_plugin_data_dir() / "previews" / f"{safe_name}.wav"
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(audio_bytes)
            saved_preview_path = str(target)
            metrics = inspect_audio_metrics(audio_bytes, "audio/wav", 24000)

        speakers_audit = [
            {
                "speaker": display_name or ("Remixed Voice" if base_voice else "Designed Voice"),
                "voice": str(voice_id),
                "voice_kind": classify_voice(str(voice_id)),
                "base_voice": base_voice,
            }
        ]
        turns_audit = [
            {
                "speaker": display_name or ("Remixed Voice" if base_voice else "Designed Voice"),
                "style": f"base_voice: {base_voice}" if base_voice else "voice_design prompt",
                "text": prompt,
                "inline_tags": [],
                "backchannels": [],
                "lint_warnings": [],
            }
        ]

        record: dict[str, Any] = {
            "id": record_id,
            "timestamp": timestamp,
            "tool": "design_or_remix_voice",
            "status": "success",
            "synthesis_mode": synthesis_mode,
            "model": MODEL_ID,
            "api_version": API_VERSION,
            "endpoint": f"/{API_VERSION}/voices",
            "output_path": saved_preview_path,
            "file_size_bytes": metrics["file_size_bytes"],
            "duration_seconds": metrics["duration_seconds"],
            "sample_rate": metrics["sample_rate"],
            "mime_type": "audio/wav" if saved_preview_path else None,
            "voice": str(voice_id),
            "base_voice": base_voice,
            "display_name": display_name,
            "gender": gender,
            "language_code": language_code,
            "speakers": speakers_audit,
            "turns": turns_audit,
            "lint_warnings": [],
            "request_payload": payload,
            "error": None,
        }
        append_audit_record(record)

        lines = [
            f"Created custom voice `{voice_id}` ({'remix of ' + base_voice if base_voice else 'designed from scratch'}).",
        ]
        if display_name:
            lines.append(f"Display Name: {display_name}")
        if saved_preview_path:
            lines.append(f"Preview Audio: `{saved_preview_path}` ({metrics['file_size_bytes']:,} bytes)")

        return _ok_result("\n".join(lines))

    except GeminiApiError as exc:
        err_record: dict[str, Any] = {
            "id": record_id,
            "timestamp": timestamp,
            "tool": "design_or_remix_voice",
            "status": "error",
            "synthesis_mode": synthesis_mode,
            "model": MODEL_ID,
            "api_version": API_VERSION,
            "endpoint": f"/{API_VERSION}/voices",
            "output_path": preview_output_raw,
            "file_size_bytes": 0,
            "duration_seconds": None,
            "sample_rate": 24000,
            "mime_type": None,
            "voice": base_voice,
            "base_voice": base_voice,
            "display_name": display_name,
            "gender": gender,
            "language_code": language_code,
            "speakers": [],
            "turns": [{"speaker": display_name, "style": "", "text": prompt, "inline_tags": [], "backchannels": [], "lint_warnings": []}],
            "lint_warnings": [],
            "request_payload": payload,
            "error": str(exc),
        }
        append_audit_record(err_record)
        return _err_result(f"design_or_remix_voice failed: {exc}")


def _handle_delete_voice(args: dict[str, Any]) -> dict[str, Any]:
    voice_id = str(args.get("voice_id") or "").strip()
    if not voice_id:
        return _err_result("Invalid arguments: 'voice_id' is required.")

    api_key = get_api_key()
    if not api_key:
        return _err_result(API_KEY_MISSING_MESSAGE)

    encoded_id = urllib.parse.quote(voice_id, safe="")
    try:
        _http_json_request("DELETE", f"voices/{encoded_id}", api_key)
    except GeminiApiError as exc:
        return _err_result(f"delete_voice failed for '{voice_id}': {exc}")

    return _ok_result(
        f"Deleted stored custom voice `{voice_id}`.",
        structured={"deleted": True, "voice_id": voice_id, "model": MODEL_ID},
    )


def _handle_open_tts_audit(args: dict[str, Any]) -> dict[str, Any]:
    record_id = str(args.get("record_id") or "").strip() or None
    limit_raw = args.get("limit", 20)
    try:
        limit = int(limit_raw)
    except (TypeError, ValueError):
        limit = 20

    records = load_audit_history()
    payload = _build_audit_view_payload(records, selected_record_id=record_id, limit=limit)

    if not records:
        summary = (
            f"Opened Gemini TTS Audit inspector (`{MODEL_ID}` / `{API_VERSION}`). "
            "No synthesis calls recorded yet."
        )
    else:
        sel = next((r for r in payload["records"] if r.get("id") == payload["selected_record_id"]), payload["records"][0])
        summary = (
            f"Opened Gemini TTS Audit inspector ({len(records)} recorded call(s)). "
            f"Selected `{sel.get('id')}` ({sel.get('synthesis_mode')}, status={sel.get('status')})."
        )
    return _ok_result(summary, structured=payload)


def _handle_app_get_audit_history(args: dict[str, Any]) -> dict[str, Any]:
    record_id = str(args.get("record_id") or "").strip() or None
    limit_raw = args.get("limit", 20)
    try:
        limit = int(limit_raw)
    except (TypeError, ValueError):
        limit = 20
    records = load_audit_history()
    payload = _build_audit_view_payload(records, selected_record_id=record_id, limit=limit)
    return _ok_result(f"Loaded {len(payload['records'])} audit record(s).", structured=payload)


def _handle_app_get_audio_data(args: dict[str, Any]) -> dict[str, Any]:
    record_id = str(args.get("record_id") or "").strip()
    if not record_id:
        return _err_result("Invalid arguments: 'record_id' is required.")

    records = load_audit_history()
    rec = next((r for r in records if r.get("id") == record_id), None)
    if rec is None:
        return _err_result(f"Audit record '{record_id}' not found.")

    out_path_str = rec.get("output_path")
    if not out_path_str:
        return _ok_result(
            "No audio file associated with this record.",
            structured={"record_id": record_id, "playable": False, "reason": "no_audio_file"},
        )

    file_path = Path(out_path_str)
    if not file_path.is_file():
        return _ok_result(
            f"Audio file no longer exists on disk: {out_path_str}",
            structured={
                "record_id": record_id,
                "playable": False,
                "reason": "file_missing",
                "output_path": out_path_str,
            },
        )

    size = file_path.stat().st_size
    if size > MAX_INLINE_AUDIO_BYTES:
        return _ok_result(
            f"Audio file ({size:,} bytes) exceeds the 8 MiB inline audition limit.",
            structured={
                "record_id": record_id,
                "playable": False,
                "too_large": True,
                "file_size_bytes": size,
                "output_path": out_path_str,
                "message": "Audio file exceeds the 8 MiB inline playback cap. Open the file directly in the side pane or system player.",
            },
        )

    raw = file_path.read_bytes()
    rec_mime = str(rec.get("mime_type") or "audio/wav").lower()
    sr = int(rec.get("sample_rate") or 24000)

    if rec_mime == "audio/l16" and not (len(raw) >= 12 and raw[:4] == b"RIFF"):
        playable_bytes = pcm16_to_wav_bytes(raw, sample_rate=sr, channels=1)
        playable_mime = "audio/wav"
    elif rec_mime in ("audio/mulaw", "audio/alaw") and not (len(raw) >= 12 and raw[:4] == b"RIFF"):
        playable_bytes = g711_to_wav_bytes(raw, rec_mime, sample_rate=sr)
        playable_mime = "audio/wav"
    else:
        playable_bytes = raw
        playable_mime = "audio/wav" if rec_mime == "audio/wav" else rec_mime

    b64 = base64.b64encode(playable_bytes).decode("ascii")
    return _ok_result(
        f"Loaded audio for {record_id} ({len(playable_bytes):,} bytes).",
        structured={
            "record_id": record_id,
            "playable": True,
            "mime_type": playable_mime,
            "base64": b64,
            "file_size_bytes": size,
            "duration_seconds": rec.get("duration_seconds"),
            "output_path": out_path_str,
        },
    )


def _handle_app_check_audit_head() -> dict[str, Any]:
    records = load_audit_history()
    latest_id = records[0].get("id") if records else None
    head = {
        "total_records": len(records),
        "latest_id": latest_id,
        "api_key_configured": get_api_key() is not None,
    }
    return _ok_result("ok", structured=head)


def call_tool(name: str, arguments: dict[str, Any] | None) -> dict[str, Any]:
    args = arguments if isinstance(arguments, dict) else {}
    if name == "generate_speech":
        return _handle_generate_speech(args)
    if name == "list_voices":
        return _handle_list_voices(args)
    if name == "design_or_remix_voice":
        return _handle_design_or_remix_voice(args)
    if name == "delete_voice":
        return _handle_delete_voice(args)
    if name == "open_tts_audit":
        return _handle_open_tts_audit(args)
    if name == "app_check_audit_head":
        return _handle_app_check_audit_head()
    if name == "app_get_audit_history":
        return _handle_app_get_audit_history(args)
    if name == "app_get_audio_data":
        return _handle_app_get_audio_data(args)
    return _err_result(f"Unknown tool: '{name}'")
