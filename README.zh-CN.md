# TTS Studio (`tts-antigravity-plugin`)

<p>
  <a href="https://antigravity.google"><img src="https://img.shields.io/badge/Google_Antigravity-Plugin-4285F4?style=flat-square" alt="Google Antigravity Plugin" height="20" /></a>
  <a href="https://github.com/Consyllus/tts-antigravity-plugin/blob/main/LICENSE"><img src="https://img.shields.io/badge/License-MIT-CB4B16?style=flat-square" alt="License: MIT" height="20" /></a>
</p>

[English](./README.md) | 简体中文

面向 **Google Antigravity** 的高表现力语音合成（TTS）插件——支持单人/多人对话合成、自定义音色设计与混音、对话内直接点播试听以及右侧参数审计面板。当前内置 **`gemini-3.8-flash-tts`**（`v1beta` Interactions & Voices 接口）。

## 使用前提

- 本机已安装 **Python 3.10+**，且命令行 `python` 可用（纯 Python 标准库实现，**无需 `pip install`**；后续会完善 macOS/Linux `python3` 与跨平台支持）。
- 拥有可调用 `gemini-3.8-flash-tts` 的 **Google AI Studio API Key**。

## 快速安装

### Antigravity 一键安装（推荐）

```bash
agy plugin install https://github.com/Consyllus/tts-antigravity-plugin
```

### 手动克隆至全局插件目录

**Windows (PowerShell)**
```powershell
git clone https://github.com/Consyllus/tts-antigravity-plugin.git "$HOME\.gemini\config\plugins\tts-studio"
```

**macOS / Linux**
```bash
git clone https://github.com/Consyllus/tts-antigravity-plugin.git ~/.gemini/config/plugins/tts-studio
```

## 配置 API Key

1. 在 Antigravity 中打开 **Customizations → Plugins → TTS Studio**。
2. 在 `tts` MCP 服务旁点击 **Configure**。
3. 填入你的 Google AI Studio API Key（`GEMINI_API_KEY`）并保存（立即生效，无需重启）。

> API Key 仅保存在本地 Antigravity 配置中，请勿直接粘贴到聊天框或提交到工作区文件。

## 核心能力

- **Skill (`gemini-tts`)**：内置结构化提示词最佳实践、30 个预置演播室音色、35 个官方英文内联人声标签（`<short pause>`、`<laugh>`、`<sigh>` 等）、`|pipe|` 双人插话反馈语法及完整 `v1beta` 参数手册。
- **MCP Server (`tts-studio_tts`)**：纯 Python 3 标准库实现，支持热重载：
  - `generate_speech`：单说话人、原生双人对话及多轮自动拼接（3 人及以上或自定义 `voice_...` 音色），支持 `.wav` / `.pcm` / `mulaw` / `alaw`，并自动镜像到对话内原生播放器直接试听。
  - `list_voices`：检索 30 个预置音色、扩展音色库及项目内已保存的自定义音色。
  - `design_or_remix_voice`：用自然语言从零设计自定义音色，或基于已有音色混音微调，并支持导出试听预览。
  - `delete_voice`：删除已保存的自定义 `voice_...` 音色。
  - `open_tts_audit`：打开右侧 **Gemini TTS 参数审计**面板，查看每次请求的音色、语气参数、标签检查警告、原始 JSON 请求体并直接试听。

## 关于与版权

- **Organization**: [Consyllus](https://consyllus.com)
- **Author**: FalsenJing
- **License**: [MIT](./LICENSE)
