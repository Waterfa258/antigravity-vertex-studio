import type {
  ActiveTab,
  MediaJobView,
  MediaKind,
  PendingAttachment,
  ProfileFormDraft,
  ProfileMode,
  SessionConfig,
  Snapshot,
  StreamJobView,
  TestResult,
} from "./types.js";

export interface AppState {
  snapshot: Snapshot | null;
  activeTab: ActiveTab;
  showParams: boolean;
  customModelDraft: string;
  configDraft: SessionConfig;
  configDirty: boolean;
  lastSyncedSessionId: string | null;
  promptDraft: string;
  pendingAttachments: PendingAttachment[];
  activeJob: StreamJobView | null;
  pendingUserPrompt: string | null;
  pendingUserAttachments: PendingAttachment[];
  pollTimer: number | null;
  busyAction: string | null;
  confirmDeleteProfileId: string | null;
  confirmClearUsage: boolean;
  usageSourceFilter: "all" | "playground" | "media_studio" | "agent";
  mediaSubTab: MediaKind;
  mediaImageDraft: {
    prompt: string;
    model: string;
    aspect_ratio: string;
    image_size: string;
  };
  mediaVideoDraft: {
    prompt: string;
    model: string;
    aspect_ratio: string;
    resolution: string;
    duration_sec: number;
    generate_audio: boolean;
    first_frame_media_id: string;
    last_frame_media_id: string;
    extend_media_id: string;
  };
  mediaMusicDraft: {
    prompt: string;
    model: string;
  };
  mediaRefIds: string[];
  mediaInlineFiles: PendingAttachment[];
  activeMediaJob: MediaJobView | null;
  mediaPollTimer: number | null;
  mediaBlobUrls: Record<string, string>;
  loadingMediaIds: Record<string, boolean>;
  mediaDirEditing: boolean;
  mediaDirDraft: string;
  confirmDeleteMediaId: string | null;
  profileFormOpen: boolean;
  profileDraft: ProfileFormDraft;
  lastTestResult: TestResult | null;
  toastMessage: string | null;
  toastType: "info" | "success" | "error";
  toastTimer: number | null;
  copiedKey: string | null;
  copyTimer: number | null;
  capabilities: {
    canMessage: boolean;
    canUpdateContext: boolean;
    canOpenLinks: boolean;
    canServerTools: boolean;
  };
}

export function createEmptyProfileDraft(mode: ProfileMode = "vertex_ai"): ProfileFormDraft {
  return {
    id: "",
    label: mode === "vertex_ai" ? "Vertex AI" : "Google AI Studio",
    mode,
    project: "",
    location: "global",
    customLocation: "",
    auth_type: "adc",
    service_account_path: "",
    api_key: "",
    default_model: "gemini-4-hydrogen",
    monthly_budget_usd: "",
    set_active: true,
  };
}

export const DEFAULT_CONFIG: SessionConfig = {
  model: "gemini-4-hydrogen",
  system_instruction: "",
  temperature: 1.0,
  top_p: 0.95,
  max_output_tokens: 8192,
  thinking_level: "high",
  include_thoughts: true,
  json_mode: false,
  response_schema: "",
  google_search: false,
};

export const state: AppState = {
  snapshot: null,
  activeTab: "playground",
  showParams: false,
  customModelDraft: "",
  configDraft: { ...DEFAULT_CONFIG },
  configDirty: false,
  lastSyncedSessionId: null,
  promptDraft: "",
  pendingAttachments: [],
  activeJob: null,
  pendingUserPrompt: null,
  pendingUserAttachments: [],
  pollTimer: null,
  busyAction: null,
  confirmDeleteProfileId: null,
  confirmClearUsage: false,
  usageSourceFilter: "all",
  mediaSubTab: "image",
  mediaImageDraft: {
    prompt: "",
    model: "gemini-nano-banana-2.1",
    aspect_ratio: "16:9",
    image_size: "1K",
  },
  mediaVideoDraft: {
    prompt: "",
    model: "gemini-omni-1.2-flash",
    aspect_ratio: "16:9",
    resolution: "720p",
    duration_sec: 8,
    generate_audio: true,
    first_frame_media_id: "",
    last_frame_media_id: "",
    extend_media_id: "",
  },
  mediaMusicDraft: {
    prompt: "",
    model: "lyria-3.5",
  },
  mediaRefIds: [],
  mediaInlineFiles: [],
  activeMediaJob: null,
  mediaPollTimer: null,
  mediaBlobUrls: {},
  loadingMediaIds: {},
  mediaDirEditing: false,
  mediaDirDraft: "",
  confirmDeleteMediaId: null,
  profileFormOpen: false,
  profileDraft: createEmptyProfileDraft("vertex_ai"),
  lastTestResult: null,
  toastMessage: null,
  toastType: "info",
  toastTimer: null,
  copiedKey: null,
  copyTimer: null,
  capabilities: {
    canMessage: false,
    canUpdateContext: false,
    canOpenLinks: true,
    canServerTools: true,
  },
};

export function escapeHtml(raw: string): string {
  return String(raw || "")
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;")
    .replace(/'/g, "&#39;");
}

export function formatUsd(amount: number): string {
  const val = Number(amount || 0);
  if (val === 0) return "$0.00";
  if (val < 0.0001) return "<$0.0001";
  if (val < 0.01) return `$${val.toFixed(4)}`;
  return `$${val.toFixed(2)}`;
}

export function formatTokens(n: number): string {
  const val = Number(n || 0);
  if (val >= 1_000_000) return `${(val / 1_000_000).toFixed(2)}M`;
  if (val >= 10_000) return `${(val / 1_000).toFixed(1)}k`;
  return val.toLocaleString("en-US");
}

export function formatBytes(bytes: number): string {
  const b = Number(bytes || 0);
  if (b >= 1024 * 1024) return `${(b / (1024 * 1024)).toFixed(1)} MB`;
  if (b >= 1024) return `${(b / 1024).toFixed(1)} KB`;
  return `${b} B`;
}

export function formatLocalTime(iso?: string): string {
  if (!iso) return "";
  try {
    const dt = new Date(iso);
    if (Number.isNaN(dt.getTime())) return iso;
    return dt.toLocaleString("zh-CN", {
      month: "2-digit",
      day: "2-digit",
      hour: "2-digit",
      minute: "2-digit",
      hour12: false,
    });
  } catch {
    return iso;
  }
}

export function pctTone(pct: number): string {
  if (pct >= 90) return "tone-danger";
  if (pct >= 75) return "tone-warn";
  return "";
}

export function isUserTyping(): boolean {
  const el = document.activeElement;
  if (!el) return false;
  const tag = el.tagName.toLowerCase();
  return tag === "textarea" || tag === "input" || tag === "select";
}

function renderInlineMarkdown(escapedLine: string): string {
  return escapedLine
    .replace(/`([^`]+)`/g, '<code class="inline-code">$1</code>')
    .replace(/\*\*([^*]+)\*\*/g, "<strong>$1</strong>")
    .replace(/\*([^*\n]+)\*/g, "<em>$1</em>");
}

/** Safe, lightweight Markdown renderer for model replies with copyable fenced code blocks. */
export function renderMarkdownLite(rawText: string, copyPrefix: string): string {
  const text = String(rawText || "");
  if (!text) return "";
  const segments = text.split(/(```[\s\S]*?```)/g);
  let codeIdx = 0;

  return segments
    .map((seg) => {
      if (seg.startsWith("```") && seg.endsWith("```") && seg.length >= 6) {
        const inner = seg.slice(3, -3);
        const firstNewline = inner.indexOf("\n");
        let lang = "";
        let code = inner;
        if (firstNewline !== -1) {
          lang = inner.slice(0, firstNewline).trim();
          code = inner.slice(firstNewline + 1);
        }
        const blockId = `${copyPrefix}-code-${codeIdx++}`;
        const encoded = btoa(unescape(encodeURIComponent(code)));
        const copied = state.copiedKey === blockId;
        return `
          <div class="code-block">
            <div class="code-block-header">
              <span class="code-lang">${escapeHtml(lang || "text")}</span>
              <button class="btn-mini" type="button" data-copy-b64="${encoded}" data-copy-key="${blockId}">
                ${copied ? "已复制" : "复制"}
              </button>
            </div>
            <pre><code>${escapeHtml(code)}</code></pre>
          </div>
        `;
      }

      const lines = escapeHtml(seg).split("\n");
      const out: string[] = [];
      let inList = false;

      for (const line of lines) {
        const trimmed = line.trim();
        if (!trimmed) {
          if (inList) {
            out.push("</ul>");
            inList = false;
          }
          continue;
        }
        const headingMatch = trimmed.match(/^(#{1,3})\s+(.+)$/);
        if (headingMatch) {
          if (inList) {
            out.push("</ul>");
            inList = false;
          }
          const lvl = headingMatch[1].length + 2;
          out.push(`<h${lvl} class="md-h">${renderInlineMarkdown(headingMatch[2])}</h${lvl}>`);
          continue;
        }
        const listMatch = trimmed.match(/^[-*]\s+(.+)$/);
        if (listMatch) {
          if (!inList) {
            out.push('<ul class="md-list">');
            inList = true;
          }
          out.push(`<li>${renderInlineMarkdown(listMatch[1])}</li>`);
          continue;
        }
        if (inList) {
          out.push("</ul>");
          inList = false;
        }
        out.push(`<p class="md-p">${renderInlineMarkdown(trimmed)}</p>`);
      }
      if (inList) out.push("</ul>");
      return out.join("");
    })
    .join("");
}
