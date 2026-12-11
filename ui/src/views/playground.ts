import { ICONS, STARTER_PROMPTS } from "../constants.js";
import {
  escapeHtml,
  formatBytes,
  formatTokens,
  formatUsd,
  renderMarkdownLite,
  state,
} from "../store.js";
import type { ChatMessage, ModelCatalogItem, Snapshot } from "../types.js";

function renderModelSelector(snap: Snapshot, currentModel: string): string {
  const models = snap.catalog.models || [];
  const groups = new Map<string, ModelCatalogItem[]>();
  for (const m of models) {
    const arr = groups.get(m.group) || [];
    arr.push(m);
    groups.set(m.group, arr);
  }
  const known = models.some((m) => m.id === currentModel);
  const optionsHtml = Array.from(groups.entries())
    .map(([groupName, items]) => {
      const opts = items
        .map(
          (m) =>
            `<option value="${escapeHtml(m.id)}" ${m.id === currentModel ? "selected" : ""}>${escapeHtml(m.label)} (${escapeHtml(m.id)})</option>`
        )
        .join("");
      return `<optgroup label="${escapeHtml(groupName)}">${opts}</optgroup>`;
    })
    .join("");

  return `
    <select class="select" id="cfg-model">
      ${optionsHtml}
      <option value="__custom__" ${!known ? "selected" : ""}>自定义 Model ID...</option>
    </select>
    ${
      !known
        ? `<input class="input mono" id="cfg-custom-model" type="text" value="${escapeHtml(
            state.customModelDraft || currentModel
          )}" placeholder="输入自定义模型 ID，例如 gemini-3.8-flash" style="margin-top:4px;" />`
        : ""
    }
  `;
}

function renderMessageCard(msg: ChatMessage, idx: number): string {
  if (msg.role === "user") {
    const atts = (msg.attachments || [])
      .map(
        (a) =>
          `<span class="att-chip">${ICONS.paperclip} ${escapeHtml(a.name)} (${formatBytes(
            a.size_bytes
          )})</span>`
      )
      .join("");
    return `
      <div class="msg-card msg-user">
        ${atts ? `<div class="attachment-row" style="margin-bottom:5px;">${atts}</div>` : ""}
        <div style="white-space:pre-wrap;">${escapeHtml(msg.text)}</div>
      </div>
    `;
  }

  const modeBadge =
    msg.mode === "ai_studio"
      ? `<span class="badge badge-studio">${ICONS.key} AI Studio</span>`
      : `<span class="badge badge-vertex">${ICONS.cloud} Vertex AI</span>`;
  const usage = msg.usage;
  const metaPills: string[] = [];
  if (msg.model) metaPills.push(`<span class="meta-pill">${escapeHtml(msg.model)}</span>`);
  if (usage && usage.total_tokens > 0) {
    metaPills.push(
      `<span class="meta-pill">${formatTokens(usage.total_tokens)} tok</span>`
    );
  }
  if (typeof msg.cost_usd === "number" && msg.cost_usd > 0) {
    metaPills.push(`<span class="meta-pill">${formatUsd(msg.cost_usd)}</span>`);
  }
  if (typeof msg.latency_ms === "number" && msg.latency_ms > 0) {
    metaPills.push(`<span class="meta-pill">${msg.latency_ms}ms</span>`);
  }
  if (msg.cancelled) metaPills.push(`<span class="badge badge-warn">已中断</span>`);

  const thoughtHtml = msg.thought
    ? `
      <details class="thought-box">
        <summary>${ICONS.brain} 思考过程 (Thinking)</summary>
        <div class="thought-content">${escapeHtml(msg.thought)}</div>
      </details>
    `
    : "";

  const groundingHtml =
    msg.grounding_sources && msg.grounding_sources.length > 0
      ? `
        <div class="grounding-list">
          ${msg.grounding_sources
            .map(
              (s) =>
                `<button type="button" class="grounding-chip" data-open-link="${escapeHtml(
                  s.uri
                )}">${ICONS.external} ${escapeHtml(s.title)}</button>`
            )
            .join("")}
        </div>
      `
      : "";

  const msgEncoded = btoa(unescape(encodeURIComponent(msg.text || "")));
  const msgCopyKey = `msg-${idx}`;
  const copied = state.copiedKey === msgCopyKey;

  const bridgeButtons = [
    state.capabilities.canUpdateContext
      ? `<button type="button" class="btn-mini btn-pill" data-attach-context="${msgEncoded}">${ICONS.link} 附带到下次对话</button>`
      : "",
    state.capabilities.canMessage
      ? `<button type="button" class="btn-mini btn-pill" data-send-main="${msgEncoded}">${ICONS.send} 发送到主对话</button>`
      : "",
  ]
    .filter(Boolean)
    .join("");

  return `
    <div class="msg-card msg-model">
      <div class="msg-header">
        <div class="row-gap">
          ${modeBadge}
          <span style="font-weight:600;color:var(--text-primary);">${escapeHtml(
            msg.profile_label || ""
          )}</span>
        </div>
        <div class="msg-meta">${metaPills.join("")}</div>
      </div>
      ${thoughtHtml}
      <div class="msg-body">${renderMarkdownLite(msg.text || "", `msg-${idx}`)}</div>
      ${groundingHtml}
      <div class="msg-actions">
        <button type="button" class="btn-mini btn-pill" data-copy-b64="${msgEncoded}" data-copy-key="${msgCopyKey}">
          ${copied ? `${ICONS.check} 已复制` : `${ICONS.copy} 复制全文`}
        </button>
        ${bridgeButtons}
      </div>
    </div>
  `;
}

export function renderPlaygroundView(snap: Snapshot): string {
  if (!snap.profiles || snap.profiles.length === 0) {
    return `
      <div class="scroll-pane">
        <div class="hero-wrap">
          <div class="hero-header">
            ${ICONS.logoLg}
            <h3 class="hero-title">欢迎使用 Vertex Studio</h3>
            <p class="hero-sub">
              在 Antigravity 内连接 Google Cloud Vertex AI 或 Google AI Studio，提供流式对话 Playground、本地 0600 密钥存储与 Agent 工具调用。
            </p>
          </div>
          <div class="onboarding-actions">
            <div class="mode-card is-vertex">
              <div class="mode-card-head">
                <h4>Vertex AI (Google Cloud)</h4>
                <span class="badge badge-vertex">${ICONS.cloud} GCP</span>
              </div>
              <ul class="check-list">
                <li>${ICONS.check}<span>支持 <code>gcloud</code> ADC 本地凭证或 Service Account JSON</span></li>
                <li>${ICONS.check}<span>自定义 GCP Project ID 与区域（推荐 <code>global</code>）</span></li>
                <li>${ICONS.check}<span>使用 Google Cloud 项目配额与企业级计费</span></li>
              </ul>
              <button type="button" class="btn btn-primary" data-quick-setup="vertex_ai">
                ${ICONS.plus} 配置 Vertex AI
              </button>
            </div>
            <div class="mode-card is-studio">
              <div class="mode-card-head">
                <h4>Google AI Studio</h4>
                <span class="badge badge-studio">${ICONS.key} API Key</span>
              </div>
              <ul class="check-list">
                <li>${ICONS.check}<span>粘贴 Gemini API Key 即可开箱使用</span></li>
                <li>${ICONS.check}<span>支持 Free Tier、按量付费与开发者账单赠金</span></li>
                <li>${ICONS.check}<span>密钥仅存本地 <code>0600</code> 文件，绝不进入聊天上下文</span></li>
              </ul>
              <button type="button" class="btn btn-studio" data-quick-setup="ai_studio">
                ${ICONS.plus} 配置 AI Studio Key
              </button>
            </div>
          </div>
        </div>
      </div>
    `;
  }

  const sess = snap.active_session;
  const cfg = state.configDraft;
  const currentModelInfo = snap.catalog.models.find((m) => m.id === cfg.model);
  const thinkingLevels = currentModelInfo?.thinking_levels || [
    "minimal",
    "low",
    "medium",
    "high",
    "xhigh",
  ];
  const activeJob = state.activeJob;
  const isStreaming = Boolean(activeJob && !activeJob.finished);

  const sessionOptions = (snap.sessions || [])
    .map(
      (s) =>
        `<option value="${escapeHtml(s.id)}" ${
          s.id === snap.active_session_id ? "selected" : ""
        }>${escapeHtml(s.title)} (${s.message_count})</option>`
    )
    .join("");

  const persistedMsgs = (sess.messages || []).map((m, i) => renderMessageCard(m, i)).join("");

  const liveStreamHtml =
    isStreaming && activeJob
      ? `
      ${
        state.pendingUserPrompt
          ? `<div class="msg-card msg-user"><div style="white-space:pre-wrap;">${escapeHtml(
              state.pendingUserPrompt
            )}</div></div>`
          : ""
      }
      <div class="msg-card msg-model">
        <div class="msg-header">
          <div class="row-gap">
            <span class="pulse-dot"></span>
            <span class="badge ${
              activeJob.mode === "ai_studio" ? "badge-studio" : "badge-vertex"
            }">${activeJob.mode === "ai_studio" ? "AI Studio" : "Vertex AI"}</span>
            <span style="font-weight:600;color:var(--text-primary);">正在生成</span>
          </div>
          <div class="msg-meta">
            <span class="meta-pill">${escapeHtml(activeJob.model)}</span>
            <span class="meta-pill">${activeJob.latency_ms}ms</span>
          </div>
        </div>
        ${
          activeJob.thought
            ? `<details class="thought-box" open><summary>${ICONS.brain} 思考过程 (Thinking)</summary><div class="thought-content">${escapeHtml(
                activeJob.thought
              )}</div></details>`
            : ""
        }
        <div class="msg-body">${
          activeJob.text
            ? renderMarkdownLite(activeJob.text, "stream")
            : '<span class="muted">正在等待首字节响应...</span>'
        }</div>
      </div>
    `
      : "";

  const threadContent =
    persistedMsgs || liveStreamHtml
      ? `${persistedMsgs}${liveStreamHtml}`
      : `
        <div class="empty-thread">
          <div class="badge ${
            snap.active_profile?.mode === "ai_studio" ? "badge-studio" : "badge-vertex"
          }">${escapeHtml(snap.active_profile?.label || "")}</div>
          <div style="font-weight:700;font-size:14.5px;color:var(--text-primary);">
            开始一个新的 Gemini 对话或文件分析
          </div>
          <p class="muted" style="margin:0;">
            支持多模态文件附件、Thinking 等级调节、Google 搜索联网与 JSON Schema 结构化输出。
          </p>
          <div class="starter-grid">
            ${STARTER_PROMPTS.map((sp, i) => {
              const encoded = btoa(unescape(encodeURIComponent(sp.prompt)));
              return `<button type="button" class="starter-chip" data-starter-b64="${encoded}" data-idx="${i}">${ICONS.sparkles} ${escapeHtml(
                sp.label
              )}</button>`;
            }).join("")}
          </div>
        </div>
      `;

  const paramsHtml = state.showParams
    ? `
      <aside class="params-panel">
        <div class="row-between">
          <strong style="font-size:12.5px;">模型与推理参数</strong>
          ${
            state.configDirty
              ? `<button type="button" class="btn-mini btn-primary" id="btn-save-params">${ICONS.check} 应用参数</button>`
              : `<span class="muted">已同步</span>`
          }
        </div>

        <div class="param-group">
          <div class="field">
            <label>模型 (Model)</label>
            ${renderModelSelector(snap, cfg.model)}
            ${
              currentModelInfo
                ? `<span class="muted">${escapeHtml(currentModelInfo.description)} · $${currentModelInfo.input_usd_per_1m}/$${currentModelInfo.output_usd_per_1m} per 1M</span>`
                : ""
            }
          </div>
          <div class="field">
            <label>System Instruction</label>
            <textarea class="textarea" id="cfg-system" placeholder="设定角色、输出语言或约束条件...">${escapeHtml(
              cfg.system_instruction
            )}</textarea>
          </div>
        </div>

        <div class="param-group">
          <div class="grid-2">
            <div class="field">
              <label>Thinking Level</label>
              <select class="select" id="cfg-thinking">
                <option value="auto" ${!cfg.thinking_level || cfg.thinking_level === "auto" ? "selected" : ""}>auto (模型默认)</option>
                ${thinkingLevels
                  .map(
                    (lvl) =>
                      `<option value="${lvl}" ${
                        cfg.thinking_level === lvl ? "selected" : ""
                      }>${lvl}</option>`
                  )
                  .join("")}
              </select>
            </div>
            <div class="field">
              <label>Max Output Tokens</label>
              <input class="input mono" id="cfg-max-tokens" type="number" min="1" max="65536" value="${
                cfg.max_output_tokens
              }" />
            </div>
          </div>
          <div class="grid-2">
            <div class="field">
              <label><span>Temperature</span><span class="mono">${cfg.temperature}</span></label>
              <input id="cfg-temp" type="range" min="0" max="2" step="0.05" value="${
                cfg.temperature
              }" />
            </div>
            <div class="field">
              <label><span>Top-P</span><span class="mono">${cfg.top_p}</span></label>
              <input id="cfg-top-p" type="range" min="0" max="1" step="0.05" value="${
                cfg.top_p
              }" />
            </div>
          </div>
        </div>

        <div class="param-group">
          <label class="switch-row">
            <span>显示思考过程 (Include Thoughts)</span>
            <span class="switch">
              <input type="checkbox" id="cfg-include-thoughts" ${cfg.include_thoughts ? "checked" : ""} />
              <span class="switch-slider"></span>
            </span>
          </label>
          <label class="switch-row">
            <span>启用 Google 搜索联网 (Grounding)</span>
            <span class="switch">
              <input type="checkbox" id="cfg-google-search" ${cfg.google_search ? "checked" : ""} />
              <span class="switch-slider"></span>
            </span>
          </label>
          <label class="switch-row">
            <span>强制 JSON 输出 (Structured Output)</span>
            <span class="switch">
              <input type="checkbox" id="cfg-json-mode" ${cfg.json_mode ? "checked" : ""} />
              <span class="switch-slider"></span>
            </span>
          </label>
          ${
            cfg.json_mode
              ? `<div class="field">
                  <label>可选 JSON Schema</label>
                  <textarea class="textarea mono" id="cfg-json-schema" placeholder='{"type":"object","properties":{"summary":{"type":"string"}}}'>${escapeHtml(
                    cfg.response_schema
                  )}</textarea>
                </div>`
              : ""
          }
        </div>
      </aside>
    `
    : "";

  const attChipsHtml =
    state.pendingAttachments.length > 0
      ? `<div class="attachment-row">
          ${state.pendingAttachments
            .map(
              (a, idx) =>
                `<span class="att-chip">${ICONS.paperclip} ${escapeHtml(
                  a.name
                )} (${formatBytes(a.size_bytes)}) <button type="button" class="btn-mini" data-remove-att="${idx}">×</button></span>`
            )
            .join("")}
        </div>`
      : "";

  return `
    <div class="playground-shell">
      <div class="session-bar">
        <div class="session-left">
          <select class="select" id="session-select" style="width:auto;max-width:190px;">
            ${sessionOptions}
          </select>
          <button type="button" class="btn-mini" id="btn-new-session">${ICONS.plus} 新对话</button>
          <button type="button" class="btn-mini" id="btn-clear-session">${ICONS.trash} 清空</button>
        </div>
        <div class="session-right">
          <button type="button" class="model-chip" id="btn-model-chip" title="点击展开或收起模型与参数面板">
            ${ICONS.bolt} ${escapeHtml(cfg.model)}${
              cfg.thinking_level && cfg.thinking_level !== "auto"
                ? ` · ${escapeHtml(cfg.thinking_level)}`
                : ""
            }
          </button>
          <button type="button" class="btn-mini" id="btn-toggle-params">
            ${ICONS.sliders} ${state.showParams ? "收起参数" : "参数"}
          </button>
        </div>
      </div>

      <div class="playground-body ${state.showParams ? "with-params" : ""}">
        ${paramsHtml}
        <div class="chat-column">
          <div class="messages-list" id="messages-list">
            ${threadContent}
          </div>
          <div class="composer-wrap">
            <div class="composer-box">
              ${attChipsHtml}
              <textarea
                class="composer-textarea"
                id="prompt-input"
                placeholder="输入提示词，或添加代码、图片、PDF 附件..."
                ${isStreaming ? "disabled" : ""}
              >${escapeHtml(state.promptDraft)}</textarea>
              <div class="composer-toolbar">
                <div class="row-gap">
                  <input type="file" id="file-picker" multiple style="display:none;" />
                  <button type="button" class="btn-mini btn-pill" id="btn-attach-file" ${
                    isStreaming ? "disabled" : ""
                  }>${ICONS.paperclip} 添加文件</button>
                  <span class="muted">⌘ / Ctrl + Enter 发送</span>
                </div>
                ${
                  isStreaming
                    ? `<button type="button" class="btn btn-danger" id="btn-stop-chat">${ICONS.stop} 停止生成</button>`
                    : `<button type="button" class="btn btn-primary" id="btn-send-chat">${ICONS.send} 发送</button>`
                }
              </div>
            </div>
          </div>
        </div>
      </div>
    </div>
  `;
}
