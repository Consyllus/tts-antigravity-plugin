import {
  App,
  applyDocumentTheme,
  applyHostStyleVariables,
} from '@modelcontextprotocol/ext-apps';
import { z } from 'zod';

interface InlineTagInfo {
  raw: string;
  name: string;
  official: boolean;
}

interface TurnAudit {
  speaker: string | null;
  style: string;
  text: string;
  inline_tags: InlineTagInfo[];
  backchannels: string[];
  lint_warnings: string[];
}

interface SpeakerAudit {
  speaker: string | null;
  voice: string;
  voice_kind: string;
  base_voice?: string | null;
}

interface AuditRecord {
  id: string;
  timestamp: string;
  tool: string;
  status: 'success' | 'error';
  synthesis_mode: string;
  model: string;
  api_version?: string;
  endpoint?: string;
  output_path: string | null;
  file_size_bytes: number;
  duration_seconds: number | null;
  sample_rate: number;
  mime_type: string | null;
  voice: string | null;
  base_voice?: string | null;
  display_name?: string | null;
  gender?: string | null;
  language_code?: string | null;
  speakers: SpeakerAudit[];
  turns: TurnAudit[];
  lint_warnings: string[];
  request_payload: unknown;
  error: string | null;
}

interface AuditViewPayload {
  view?: string;
  model?: string;
  api_version?: string;
  api_key_configured?: boolean;
  selected_record_id?: string | null;
  total_records?: number;
  records?: AuditRecord[];
}

interface AudioDataPayload {
  record_id: string;
  playable: boolean;
  mime_type?: string;
  base64?: string;
  too_large?: boolean;
  reason?: string;
  message?: string;
  file_size_bytes?: number;
  output_path?: string;
}

const OFFICIAL_TAGS = new Set([
  'short pause', 'long pause', 'breath', 'heavy breath', 'exhales', 'pant', 'yawn',
  'laugh', 'laughter', 'chuckle', 'chuckles', 'giggle', 'snicker', 'cackle', 'cheer',
  'sigh', 'sighs', 'phew', 'pff', 'groan', 'grunt', 'argh', 'tsk', 'gasp', 'cry',
  'sob', 'whimper', 'scream', 'shriek', 'shout', 'growl', 'grr', 'hiss', 'moan',
  'cough', 'throat-clearing', 'sneeze', 'snort', 'whispers', 'whispering',
]);

const MODE_LABELS: Record<string, string> = {
  single_speaker: '单说话人 (single_speaker)',
  native_multi_speaker: '原生双人对话 (speakers)',
  stitched_pcm_multi_turn: '多轮拼接 (audio/l16)',
  voice_design: '音色设计 (prompted)',
  voice_remix: '音色混音 (base_voice)',
};

const VOICE_KIND_LABELS: Record<string, string> = {
  prebuilt_studio: '预置音色',
  extended_library: '扩展音色库',
  custom_stored: '自定义音色 (voice_...)',
  custom_stateless: '无状态密钥 (voicekey_...)',
};

const state = {
  model: 'gemini-3.8-flash-tts',
  apiVersion: 'v1beta',
  apiKeyConfigured: true,
  totalRecords: 0,
  records: [] as AuditRecord[],
  selectedId: null as string | null,
  loadingHistory: false,
  loadingToolRun: false,
  audioCache: new Map<string, { url?: string; info: AudioDataPayload }>(),
  audioLoadingId: null as string | null,
  auxPaneNotice: null as string | null,
  canToggleAuxPane: true,
  receivedToolInput: false,
  receivedInitialResult: false,
  hasToolSelection: false,
};

const rootEl = document.getElementById('app') as HTMLElement;

const app = new App({ name: 'Gemini TTS Audit', version: '1.0.0' }, {});

function applyThemeContext(ctx: ReturnType<App['getHostContext']>): void {
  if (!ctx) return;
  if (ctx.theme) {
    applyDocumentTheme(ctx.theme);
  }
  if (ctx.styles?.variables) {
    applyHostStyleVariables(ctx.styles.variables);
  }
}

function el<K extends keyof HTMLElementTagNameMap>(
  tag: K,
  className?: string,
  text?: string,
): HTMLElementTagNameMap[K] {
  const node = document.createElement(tag);
  if (className) node.className = className;
  if (text !== undefined) node.textContent = text;
  return node;
}

function formatBytes(bytes: number): string {
  if (!bytes || bytes <= 0) return '0 B';
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(2)} MB`;
}

function formatDuration(sec: number | null): string {
  if (sec === null || sec === undefined || Number.isNaN(sec)) return '—';
  if (sec < 60) return `${sec.toFixed(2)}s`;
  const m = Math.floor(sec / 60);
  const s = (sec % 60).toFixed(1).padStart(4, '0');
  return `${m}分${s}秒`;
}

function formatTime(iso: string): string {
  try {
    const d = new Date(iso);
    if (Number.isNaN(d.getTime())) return iso;
    return d.toLocaleTimeString('zh-CN', { hour: '2-digit', minute: '2-digit', second: '2-digit' });
  } catch {
    return iso;
  }
}

function formatFullTimestamp(iso: string): string {
  try {
    const d = new Date(iso);
    if (Number.isNaN(d.getTime())) return iso;
    return d.toLocaleString('zh-CN');
  } catch {
    return iso;
  }
}

function summarizeVoices(rec: AuditRecord): string {
  if (rec.synthesis_mode === 'single_speaker') {
    return rec.voice || (rec.speakers?.[0]?.voice ?? 'Kore');
  }
  if (rec.synthesis_mode === 'voice_design' || rec.synthesis_mode === 'voice_remix') {
    const name = rec.display_name || rec.voice || '自定义音色';
    return rec.base_voice ? `${name} (base_voice: ${rec.base_voice})` : name;
  }
  if (rec.speakers && rec.speakers.length > 0) {
    return rec.speakers.map((s) => `${s.speaker || '说话人'}: ${s.voice}`).join(' · ');
  }
  return rec.voice || '—';
}

function toFileUri(rawPath: string): string {
  const normalized = rawPath.replace(/\\/g, '/');
  if (normalized.startsWith('file://')) return normalized;

  // Windows drive path: C:/Users/name/桌面/a#1.wav -> file:///C:/Users/name/%E6%A1%8C%E9%9D%A2/a%231.wav
  const driveMatch = normalized.match(/^([A-Za-z]:)\/(.*)$/);
  if (driveMatch) {
    const drive = driveMatch[1];
    const encodedRest = driveMatch[2]
      .split('/')
      .map((seg) => encodeURIComponent(seg))
      .join('/');
    return `file:///${drive}/${encodedRest}`;
  }

  // UNC path: //server/share/path
  if (normalized.startsWith('//')) {
    const parts = normalized.slice(2).split('/').map((seg) => encodeURIComponent(seg));
    return `file://${parts.join('/')}`;
  }

  // POSIX absolute path: /path/to/file
  if (normalized.startsWith('/')) {
    const encodedRest = normalized
      .slice(1)
      .split('/')
      .map((seg) => encodeURIComponent(seg))
      .join('/');
    return `file:///${encodedRest}`;
  }

  const encodedRel = normalized
    .split('/')
    .map((seg) => encodeURIComponent(seg))
    .join('/');
  return `file:///${encodedRel}`;
}

function setAudioCacheEntry(
  recordId: string,
  entry: { url?: string; info: AudioDataPayload },
): void {
  const prev = state.audioCache.get(recordId);
  if (prev?.url && prev.url !== entry.url) {
    URL.revokeObjectURL(prev.url);
  }
  state.audioCache.set(recordId, entry);
}

function pruneAudioCache(validIds: Set<string>): void {
  for (const [id, entry] of state.audioCache.entries()) {
    if (!validIds.has(id)) {
      if (entry.url) {
        URL.revokeObjectURL(entry.url);
      }
      state.audioCache.delete(id);
    }
  }
}

function base64ToBlobUrl(b64: string, mimeType: string): string {
  const binary = atob(b64);
  const len = binary.length;
  const bytes = new Uint8Array(len);
  for (let i = 0; i < len; i += 1) {
    bytes[i] = binary.charCodeAt(i);
  }
  const blob = new Blob([bytes], { type: mimeType || 'audio/wav' });
  return URL.createObjectURL(blob);
}

function getSelectedRecord(): AuditRecord | null {
  if (!state.records.length) return null;
  if (state.selectedId) {
    const found = state.records.find((r) => r.id === state.selectedId);
    if (found) return found;
  }
  return state.records[0];
}

async function fetchAudioForRecord(record: AuditRecord): Promise<void> {
  if (!record.output_path || record.status !== 'success') return;
  if (state.audioCache.has(record.id) || state.audioLoadingId === record.id) return;

  state.audioLoadingId = record.id;
  render();

  try {
    const res = await app.callServerTool({
      name: 'app_get_audio_data',
      arguments: { record_id: record.id },
    });
    const sc = (res as { structuredContent?: AudioDataPayload }).structuredContent;
    if (sc) {
      let url: string | undefined;
      if (sc.playable && sc.base64) {
        url = base64ToBlobUrl(sc.base64, sc.mime_type || 'audio/wav');
      }
      setAudioCacheEntry(record.id, { url, info: sc });
    }
  } catch (err) {
    setAudioCacheEntry(record.id, {
      info: {
        record_id: record.id,
        playable: false,
        message: `加载音频试听失败：${String(err)}`,
      },
    });
  } finally {
    if (state.audioLoadingId === record.id) {
      state.audioLoadingId = null;
    }
    render();
  }
}

async function refreshHistory(selectId?: string | null, explicitSelect = false): Promise<void> {
  state.loadingHistory = true;
  render();
  try {
    const args: Record<string, unknown> = { limit: 20 };
    if (selectId) args.record_id = selectId;
    const res = await app.callServerTool({
      name: 'app_get_audit_history',
      arguments: args,
    });
    const sc = (res as { structuredContent?: AuditViewPayload }).structuredContent;
    if (sc) {
      applyAuditPayload(sc, {
        fromToolResult: false,
        explicitSelectId: explicitSelect ? (selectId ?? undefined) : undefined,
      });
    }
  } catch {
    // Keep current state cleanly
  } finally {
    state.loadingHistory = false;
    render();
  }
}

function applyAuditPayload(
  payload: AuditViewPayload,
  opts: { fromToolResult?: boolean; explicitSelectId?: string } = {},
): void {
  if (payload.model) state.model = payload.model;
  if (payload.api_version) state.apiVersion = payload.api_version;
  if (typeof payload.api_key_configured === 'boolean') {
    state.apiKeyConfigured = payload.api_key_configured;
  }
  if (typeof payload.total_records === 'number') {
    state.totalRecords = payload.total_records;
  }
  if (Array.isArray(payload.records)) {
    state.records = payload.records;
    pruneAudioCache(new Set(state.records.map((r) => r.id)));
  }

  const currentStillExists = Boolean(
    state.selectedId && state.records.some((r) => r.id === state.selectedId),
  );

  if (opts.fromToolResult) {
    if (payload.selected_record_id) {
      state.selectedId = payload.selected_record_id;
      state.hasToolSelection = true;
    } else if (!currentStillExists && state.records.length > 0) {
      state.selectedId = state.records[0].id;
    }
  } else if (opts.explicitSelectId) {
    state.selectedId = opts.explicitSelectId;
  } else if (!currentStillExists) {
    if (payload.selected_record_id) {
      state.selectedId = payload.selected_record_id;
    } else if (state.records.length > 0) {
      state.selectedId = state.records[0].id;
    } else {
      state.selectedId = null;
    }
  }

  state.auxPaneNotice = null;
  const selected = getSelectedRecord();
  if (selected) {
    void fetchAudioForRecord(selected);
  }
}

async function openFileInSidePane(filePath: string): Promise<void> {
  state.auxPaneNotice = null;
  const uri = toFileUri(filePath);
  try {
    const result = await app.request(
      {
        method: 'com.google.antigravity/toggle-aux-pane',
        params: { tabType: 'fileView', uri },
      },
      z.object({ isError: z.boolean().optional() }).passthrough(),
    );
    if (result?.isError) {
      state.auxPaneNotice = '当前视图不支持侧边栏文件预览（仅在对话侧边栏中可用）。';
      render();
    }
  } catch {
    state.canToggleAuxPane = false;
    state.auxPaneNotice = '当前宿主视图不支持侧边栏文件跳转。';
    render();
  }
}

function renderAnnotatedTranscript(container: HTMLElement, text: string): void {
  // Tokenize <angle tags>, |pipe backchannels|, and suspicious [square bracket tags]
  const tokenRe = /(<[^<>\n]{1,48}>|\|[^|\n]{1,120}\||\[[^\[\]\n]{1,36}\])/g;
  let lastIdx = 0;
  let match: RegExpExecArray | null;

  while ((match = tokenRe.exec(text)) !== null) {
    if (match.index > lastIdx) {
      container.appendChild(document.createTextNode(text.slice(lastIdx, match.index)));
    }
    const token = match[0];
    if (token.startsWith('<') && token.endsWith('>')) {
      const inner = token.slice(1, -1).trim();
      const isOfficial = OFFICIAL_TAGS.has(inner.toLowerCase());
      const span = el('span', isOfficial ? 'tok-tag' : 'tok-tag-warn', token);
      span.title = isOfficial
        ? '官方内联人声标签 (<...>)'
        : '非标准或非英文内联标签（建议使用英文官方标签）';
      container.appendChild(span);
    } else if (token.startsWith('|') && token.endsWith('|')) {
      const span = el('span', 'tok-pipe', token);
      span.title = '双人插话 / 重叠语音片段 (|...|)';
      container.appendChild(span);
    } else if (token.startsWith('[') && token.endsWith(']')) {
      const inner = token.slice(1, -1).trim();
      if (inner && !/^\d+$/.test(inner)) {
        const span = el('span', 'tok-tag-warn', token);
        span.title = '检测到方括号 — 内联人声标签请改用英文尖括号 <...>';
        container.appendChild(span);
      } else {
        container.appendChild(document.createTextNode(token));
      }
    }
    lastIdx = match.index + token.length;
  }

  if (lastIdx < text.length) {
    container.appendChild(document.createTextNode(text.slice(lastIdx)));
  }
}

function renderSyntaxHighlightedJson(container: HTMLElement, value: unknown): void {
  const jsonText = JSON.stringify(value ?? {}, null, 2);
  const tokenRe = /("(?:\\.|[^"\\])*"\s*:)|("(?:\\.|[^"\\])*")|\b(true|false)\b|\b(null)\b|(-?\d+(?:\.\d+)?(?:[eE][+-]?\d+)?)/g;
  let lastIdx = 0;
  let match: RegExpExecArray | null;

  while ((match = tokenRe.exec(jsonText)) !== null) {
    if (match.index > lastIdx) {
      container.appendChild(document.createTextNode(jsonText.slice(lastIdx, match.index)));
    }
    if (match[1]) {
      const keyPart = match[1].slice(0, -1);
      container.appendChild(el('span', 'json-key', keyPart));
      container.appendChild(document.createTextNode(':'));
    } else if (match[2]) {
      container.appendChild(el('span', 'json-str', match[2]));
    } else if (match[3]) {
      container.appendChild(el('span', 'json-bool', match[3]));
    } else if (match[4]) {
      container.appendChild(el('span', 'json-null', match[4]));
    } else if (match[5]) {
      container.appendChild(el('span', 'json-num', match[5]));
    }
    lastIdx = match.index + match[0].length;
  }
  if (lastIdx < jsonText.length) {
    container.appendChild(document.createTextNode(jsonText.slice(lastIdx)));
  }
}

async function copyText(text: string, button: HTMLButtonElement): Promise<void> {
  const orig = button.textContent || '复制 JSON';
  try {
    if (navigator.clipboard && navigator.clipboard.writeText) {
      await navigator.clipboard.writeText(text);
    } else {
      const ta = document.createElement('textarea');
      ta.value = text;
      ta.style.position = 'fixed';
      ta.style.opacity = '0';
      document.body.appendChild(ta);
      ta.select();
      document.execCommand('copy');
      document.body.removeChild(ta);
    }
    button.textContent = '已复制！';
    window.setTimeout(() => {
      button.textContent = orig;
    }, 1400);
  } catch {
    button.textContent = '复制失败';
    window.setTimeout(() => {
      button.textContent = orig;
    }, 1400);
  }
}

function buildHeader(): HTMLElement {
  const header = el('header', 'app-header');
  const brand = el('div', 'header-brand');

  const title = el('h1', 'brand-title');
  title.appendChild(el('span', 'brand-dot'));
  title.appendChild(document.createTextNode('Gemini TTS 参数审计'));
  brand.appendChild(title);

  brand.appendChild(el('span', 'pill pill-model', `🔒 ${state.model} · ${state.apiVersion}`));
  brand.appendChild(el('span', 'pill pill-readonly', '只读视图'));

  const actions = el('div', 'header-actions');
  const refreshBtn = el('button', 'btn btn-sm', state.loadingHistory ? '刷新中…' : '↻ 刷新');
  refreshBtn.type = 'button';
  refreshBtn.disabled = state.loadingHistory;
  refreshBtn.addEventListener('click', () => {
    void refreshHistory(state.selectedId, Boolean(state.selectedId));
  });
  actions.appendChild(refreshBtn);

  header.appendChild(brand);
  header.appendChild(actions);
  return header;
}

function buildHistoryPanel(selected: AuditRecord | null): HTMLElement {
  const aside = el('aside', 'history-panel');
  const head = el('div', 'history-header');
  head.appendChild(el('span', undefined, '最近调用记录'));
  head.appendChild(el('span', undefined, `${state.records.length}/${state.totalRecords || state.records.length}`));
  aside.appendChild(head);

  const list = el('div', 'history-list');
  for (const rec of state.records) {
    const isActive = selected?.id === rec.id;
    const item = el('button', isActive ? 'history-item active' : 'history-item');
    item.type = 'button';
    item.addEventListener('click', () => {
      state.selectedId = rec.id;
      state.auxPaneNotice = null;
      render();
      void fetchAudioForRecord(rec);
    });

    const top = el('div', 'history-item-top');
    const modeLabel = MODE_LABELS[rec.synthesis_mode] || rec.synthesis_mode;
    top.appendChild(el('span', 'history-mode', modeLabel));
    top.appendChild(el('span', rec.status === 'success' ? 'status-dot ok' : 'status-dot err'));

    const meta = el('div', 'history-meta', summarizeVoices(rec));
    const sub = el('div', 'history-sub');
    sub.appendChild(el('span', undefined, formatTime(rec.timestamp)));

    const rightSub = el('span');
    const warnCount = rec.lint_warnings?.length || 0;
    if (warnCount > 0) {
      rightSub.appendChild(el('span', 'warn-badge', `⚠ ${warnCount} · `));
    }
    rightSub.appendChild(document.createTextNode(formatDuration(rec.duration_seconds)));
    sub.appendChild(rightSub);

    item.appendChild(top);
    item.appendChild(meta);
    item.appendChild(sub);
    list.appendChild(item);
  }
  aside.appendChild(list);
  return aside;
}

function buildAudioCard(rec: AuditRecord): HTMLElement {
  const card = el('section', 'card');
  const head = el('div', 'card-title-row');
  head.appendChild(el('h2', 'card-title', '音频试听与输出指标'));
  head.appendChild(
    el(
      'span',
      rec.status === 'success' ? 'pill pill-success' : 'pill pill-error',
      rec.status === 'success' ? '成功' : '失败',
    ),
  );
  card.appendChild(head);

  const cached = state.audioCache.get(rec.id);
  if (rec.status === 'success' && rec.output_path) {
    if (state.audioLoadingId === rec.id) {
      card.appendChild(el('p', 'inline-note', '正在加载音频缓冲…'));
    } else if (cached?.url) {
      const audio = document.createElement('audio');
      audio.className = 'audio-player';
      audio.controls = true;
      audio.preload = 'metadata';
      audio.src = cached.url;
      card.appendChild(audio);
    } else if (cached?.info && !cached.info.playable) {
      const msg =
        cached.info.reason === 'file_missing'
          ? '输出路径下的音频文件已被移动或删除。'
          : cached.info.too_large
            ? '音频文件超过 8 MiB 内联试听上限，请直接在侧边栏或本地播放器打开。'
            : cached.info.message || '当前记录暂无可试听音频。';
      card.appendChild(el('div', 'banner banner-warning', msg));
    }
  } else {
    card.appendChild(el('p', 'inline-note', '本次调用未保存可播放的音频文件。'));
  }

  const metrics = el('div', 'metrics-grid');
  const addMetric = (label: string, val: string) => {
    const chip = el('span', 'metric-chip');
    chip.appendChild(document.createTextNode(`${label}：`));
    chip.appendChild(el('strong', undefined, val));
    metrics.appendChild(chip);
  };
  addMetric('时长', formatDuration(rec.duration_seconds));
  addMetric('采样率 (sample_rate)', rec.sample_rate ? `${rec.sample_rate.toLocaleString()} Hz` : '—');
  addMetric('编码 (mime_type)', rec.mime_type || '—');
  addMetric('文件大小', formatBytes(rec.file_size_bytes));
  addMetric('调用时间', formatFullTimestamp(rec.timestamp));
  card.appendChild(metrics);

  if (rec.output_path) {
    const pathRow = el('div', 'path-row');
    pathRow.appendChild(el('span', 'path-code', rec.output_path));
    if (state.canToggleAuxPane) {
      const openBtn = el('button', 'btn btn-sm', '在侧边栏定位文件');
      openBtn.type = 'button';
      openBtn.addEventListener('click', () => {
        if (rec.output_path) {
          void openFileInSidePane(rec.output_path);
        }
      });
      pathRow.appendChild(openBtn);
    }
    card.appendChild(pathRow);
  }

  if (state.auxPaneNotice) {
    card.appendChild(el('p', 'inline-note', state.auxPaneNotice));
  }

  return card;
}

function buildVoiceCard(rec: AuditRecord): HTMLElement {
  const card = el('section', 'card');
  const head = el('div', 'card-title-row');
  head.appendChild(el('h2', 'card-title', '音色与合成配置 (speech_config)'));
  const modeLabel = MODE_LABELS[rec.synthesis_mode] || rec.synthesis_mode;
  head.appendChild(el('span', 'pill pill-mode', modeLabel));
  card.appendChild(head);

  const metaLine = el('div', 'metrics-grid');
  const ep = el('span', 'metric-chip');
  ep.appendChild(document.createTextNode('接口：'));
  ep.appendChild(el('strong', 'mono', `POST ${rec.endpoint || '/v1beta/interactions'}`));
  metaLine.appendChild(ep);

  const modelChip = el('span', 'metric-chip');
  modelChip.appendChild(document.createTextNode('模型 (model)：'));
  modelChip.appendChild(el('strong', 'mono', rec.model || state.model));
  metaLine.appendChild(modelChip);

  if (rec.base_voice) {
    const baseChip = el('span', 'metric-chip');
    baseChip.appendChild(document.createTextNode('基础音色 (base_voice)：'));
    baseChip.appendChild(el('strong', 'mono', rec.base_voice));
    metaLine.appendChild(baseChip);
  }
  card.appendChild(metaLine);

  const rows: SpeakerAudit[] =
    rec.speakers && rec.speakers.length > 0
      ? rec.speakers
      : rec.voice
        ? [{ speaker: null, voice: rec.voice, voice_kind: rec.voice.startsWith('voice_') ? 'custom_stored' : 'prebuilt_studio' }]
        : [];

  if (rows.length > 0) {
    const table = el('table', 'voice-table');
    const thead = document.createElement('thead');
    const hr = document.createElement('tr');
    hr.appendChild(el('th', undefined, '说话人 (speaker)'));
    hr.appendChild(el('th', undefined, '音色标识 (voice)'));
    hr.appendChild(el('th', undefined, '音色类型'));
    thead.appendChild(hr);
    table.appendChild(thead);

    const tbody = document.createElement('tbody');
    for (const row of rows) {
      const tr = document.createElement('tr');
      tr.appendChild(el('td', undefined, row.speaker || '（单说话人）'));
      tr.appendChild(el('td', 'mono', row.voice));
      const kindTd = document.createElement('td');
      const isCustom = row.voice_kind === 'custom_stored' || row.voice_kind === 'custom_stateless';
      kindTd.appendChild(
        el(
          'span',
          isCustom ? 'pill pill-custom' : 'pill pill-prebuilt',
          VOICE_KIND_LABELS[row.voice_kind] || row.voice_kind,
        ),
      );
      tr.appendChild(kindTd);
      tbody.appendChild(tr);
    }
    table.appendChild(tbody);
    card.appendChild(table);
  }

  return card;
}

function buildLintCard(rec: AuditRecord): HTMLElement {
  const warnings = rec.lint_warnings || [];
  if (warnings.length === 0) {
    return el('div', 'banner banner-success', '✓ 提示词合规检查通过：正文中未检测到方括号标签、说话人前缀或舞台指示混入。');
  }
  const box = el('section', 'banner banner-warning');
  box.appendChild(el('div', 'banner-title', `⚠ 提示词合规告警（${warnings.length} 项）`));
  const ul = el('ul', 'warn-list');
  for (const w of warnings) {
    ul.appendChild(el('li', undefined, w));
  }
  box.appendChild(ul);
  return box;
}

function buildTurnsCard(rec: AuditRecord): HTMLElement {
  const card = el('section', 'card');
  const head = el('div', 'card-title-row');
  const isVoicePrompt = rec.synthesis_mode === 'voice_design' || rec.synthesis_mode === 'voice_remix';
  head.appendChild(
    el('h2', 'card-title', isVoicePrompt ? '音色设定提示词 (prompted.input)' : '逐轮参数与逐字稿审计 (speech_metadata & text)'),
  );
  head.appendChild(el('span', 'pill pill-readonly', `共 ${rec.turns?.length || 0} 轮`));
  card.appendChild(head);

  const stack = el('div', 'turns-stack');
  const turns = rec.turns || [];
  turns.forEach((turn, idx) => {
    const tc = el('article', 'turn-card');
    const th = el('div', 'turn-head');
    th.appendChild(el('span', 'turn-index', `#${idx + 1}`));
    if (turn.speaker) {
      th.appendChild(el('span', 'turn-speaker', `speaker: ${turn.speaker}`));
    }
    if (turn.style && turn.style.trim()) {
      th.appendChild(el('span', 'turn-style', `style: ${turn.style}`));
    } else {
      th.appendChild(el('span', 'turn-style-empty', 'style: （未指定 — 默认自然语态）'));
    }
    tc.appendChild(th);

    const body = el('div', 'turn-text');
    renderAnnotatedTranscript(body, turn.text || '');
    tc.appendChild(body);

    const tagCount = turn.inline_tags?.length || 0;
    const pipeCount = turn.backchannels?.length || 0;
    const turnWarnCount = turn.lint_warnings?.length || 0;
    if (tagCount > 0 || pipeCount > 0 || turnWarnCount > 0) {
      const foot = el('div', 'turn-footer');
      if (tagCount > 0) foot.appendChild(el('span', undefined, `内联标签 (<...>): ${tagCount}`));
      if (pipeCount > 0) foot.appendChild(el('span', undefined, `插话片段 (|...|): ${pipeCount}`));
      if (turnWarnCount > 0) foot.appendChild(el('span', 'warn-badge', `合规告警: ${turnWarnCount}`));
      tc.appendChild(foot);
    }

    stack.appendChild(tc);
  });

  card.appendChild(stack);
  return card;
}

function buildRawPayloadCard(rec: AuditRecord): HTMLElement {
  const details = el('details', 'raw-details');
  const summary = el('summary', 'raw-summary');
  summary.appendChild(
    el('span', undefined, `▸ 原始 API 请求体 (POST ${rec.endpoint || '/v1beta/interactions'})`),
  );

  const copyBtn = el('button', 'btn btn-sm', '复制 JSON');
  copyBtn.type = 'button';
  copyBtn.addEventListener('click', (evt) => {
    evt.preventDefault();
    evt.stopPropagation();
    void copyText(JSON.stringify(rec.request_payload ?? {}, null, 2), copyBtn);
  });
  summary.appendChild(copyBtn);
  details.appendChild(summary);

  const pre = el('pre', 'raw-pre');
  const code = document.createElement('code');
  renderSyntaxHighlightedJson(code, rec.request_payload);
  pre.appendChild(code);
  details.appendChild(pre);
  return details;
}

function buildInspector(rec: AuditRecord | null): HTMLElement {
  const main = el('main', 'inspector');

  if (!state.apiKeyConfigured) {
    main.appendChild(
      el(
        'div',
        'banner banner-info',
        '尚未配置 GEMINI_API_KEY。请在 gemini-tts 插件设置页点击 tts 服务旁的 Configure 填入密钥。',
      ),
    );
  }

  if (state.loadingToolRun) {
    main.appendChild(el('div', 'banner banner-info', '正在调用 gemini-3.8-flash-tts 合成语音…'));
  }

  if (!rec) {
    const empty = el('div', 'empty-state');
    empty.appendChild(el('h2', undefined, '暂无语音合成审计记录'));
    empty.appendChild(
      el(
        'p',
        undefined,
        '在对话中调用 generate_speech 或 design_or_remix_voice 后，即可在此只读审计 voice、speech_metadata.style、内联 <vocal tags>、提示词合规检查结果及原始 v1beta 请求 JSON。',
      ),
    );
    main.appendChild(empty);
    return main;
  }

  if (rec.status === 'error' && rec.error) {
    const errBox = el('div', 'banner banner-danger');
    errBox.appendChild(el('div', 'banner-title', 'API 请求错误'));
    errBox.appendChild(el('div', undefined, rec.error));
    main.appendChild(errBox);
  }

  main.appendChild(buildAudioCard(rec));
  main.appendChild(buildVoiceCard(rec));
  main.appendChild(buildLintCard(rec));
  main.appendChild(buildTurnsCard(rec));
  main.appendChild(buildRawPayloadCard(rec));
  return main;
}

function render(): void {
  rootEl.textContent = '';
  const shell = el('div', 'app-shell');
  shell.appendChild(buildHeader());

  const selected = getSelectedRecord();
  const workspace = el('div', 'workspace');
  if (state.records.length > 0) {
    workspace.appendChild(buildHistoryPanel(selected));
  }
  workspace.appendChild(buildInspector(selected));
  shell.appendChild(workspace);
  rootEl.appendChild(shell);
}

// Register all handlers BEFORE app.connect() so no initial notification is missed.
app.ontoolinput = () => {
  state.receivedToolInput = true;
  state.loadingToolRun = true;
  render();
};

app.ontoolresult = (result) => {
  state.loadingToolRun = false;
  state.receivedInitialResult = true;
  const sc = (result as { structuredContent?: AuditViewPayload })?.structuredContent;
  if (sc && (Array.isArray(sc.records) || sc.view === 'audit')) {
    applyAuditPayload(sc, { fromToolResult: true });
  } else {
    void refreshHistory(state.selectedId, Boolean(state.selectedId));
  }
  render();
};

app.ontoolcancelled = () => {
  state.loadingToolRun = false;
  render();
};

app.onhostcontextchanged = (ctx) => {
  applyThemeContext(ctx);
};

let pollInFlight = false;

async function pollAuditHead(): Promise<void> {
  if (pollInFlight || state.loadingHistory || document.visibilityState === 'hidden') return;
  const activeAudio = rootEl.querySelector('audio') as HTMLAudioElement | null;
  const isPlaying = Boolean(activeAudio && !activeAudio.paused && !activeAudio.ended);
  if (isPlaying) return; // Never interrupt active audio playback with a DOM re-render

  pollInFlight = true;
  try {
    const res = await app.callServerTool({
      name: 'app_check_audit_head',
      arguments: {},
    });
    const head = (res as {
      structuredContent?: { total_records?: number; latest_id?: string | null; api_key_configured?: boolean };
    }).structuredContent;
    if (!head) return;

    const currentLatestId = state.records[0]?.id ?? null;
    const newLatestId = head.latest_id ?? null;
    const totalChanged = typeof head.total_records === 'number' && head.total_records !== state.totalRecords;
    const keyChanged =
      typeof head.api_key_configured === 'boolean' && head.api_key_configured !== state.apiKeyConfigured;

    if (newLatestId && newLatestId !== currentLatestId) {
      await refreshHistory(newLatestId, true);
    } else if (totalChanged || keyChanged) {
      await refreshHistory(state.selectedId, Boolean(state.selectedId));
    }
  } catch {
    // Ignore transient polling errors silently
  } finally {
    pollInFlight = false;
  }
}

async function bootstrap(): Promise<void> {
  render();
  await app.connect();
  applyThemeContext(app.getHostContext());

  // On the global full-page surface (no conversation/side pane), hide side-pane file toggle upfront.
  const caps = app.getHostCapabilities();
  if (!caps?.message) {
    state.canToggleAuxPane = false;
    render();
  }

  // Defer fallback history fetch slightly so async host postMessage delivery of
  // ontoolinput / ontoolresult for a specific historical record is never raced.
  window.setTimeout(() => {
    if (!state.receivedToolInput && !state.receivedInitialResult && state.records.length === 0) {
      void refreshHistory(state.selectedId, false);
    }
  }, 220);

  // Silent background auto-sync so newly synthesized speech appears automatically
  // without the model ever calling open_tts_audit.
  window.setInterval(() => {
    void pollAuditHead();
  }, 2500);
  document.addEventListener('visibilitychange', () => {
    if (document.visibilityState === 'visible') {
      void pollAuditHead();
    }
  });
  window.addEventListener('focus', () => {
    void pollAuditHead();
  });
}

void bootstrap();
