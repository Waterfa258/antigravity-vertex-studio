import { BUDGET_PRESETS, ICONS } from "../constants.js";
import { escapeHtml, formatUsd, state } from "../store.js";
import type { MaskedProfile, Snapshot } from "../types.js";

function renderProfileCard(p: MaskedProfile): string {
  const isVertex = p.mode === "vertex_ai";
  const modeBadge = isVertex
    ? `<span class="badge badge-vertex">Vertex AI</span>`
    : `<span class="badge badge-studio">AI Studio</span>`;
  const activeBadge = p.is_active
    ? `<span class="badge badge-ok"><span class="status-dot"></span> 当前使用</span>`
    : "";

  const credLine = isVertex
    ? p.auth_type === "service_account"
      ? `Service Account: ${p.service_account_path || "未指定"} ${
          p.service_account_exists ? "(文件存在)" : "(未找到文件)"
        }`
      : `Google Cloud ADC · Project: ${p.project || "(自动检测)"} · Region: ${p.location}`
    : `API Key: ${p.has_api_key ? p.api_key_masked : "未填写"}`;

  const confirming = state.confirmDeleteProfileId === p.id;
  const testing = state.busyAction === `test:${p.id}`;

  return `
    <div class="profile-card ${p.is_active ? "is-active" : ""}">
      <div class="row-between">
        <div class="row-gap">
          <span class="mode-avatar ${isVertex ? "vertex" : "studio"}">
            ${isVertex ? ICONS.cloud : ICONS.key}
          </span>
          <strong style="font-size:13.5px;">${escapeHtml(p.label)}</strong>
          ${modeBadge}
          ${activeBadge}
        </div>
        <div class="row-gap">
          ${
            !p.is_active
              ? `<button type="button" class="btn-mini" data-activate-profile="${escapeHtml(p.id)}">设为当前</button>`
              : ""
          }
          <button type="button" class="btn-mini" data-test-profile="${escapeHtml(p.id)}" ${
            testing ? "disabled" : ""
          }>${ICONS.bolt} ${testing ? "测试中..." : "测试连接"}</button>
          <button type="button" class="btn-mini" data-edit-profile="${escapeHtml(p.id)}">${ICONS.edit} 编辑</button>
          ${
            confirming
              ? `<button type="button" class="btn-mini btn-danger" data-confirm-del-profile="${escapeHtml(
                  p.id
                )}">确认删除</button>
                 <button type="button" class="btn-mini" data-cancel-del-profile>取消</button>`
              : `<button type="button" class="btn-mini" data-ask-del-profile="${escapeHtml(p.id)}">${ICONS.trash} 删除</button>`
          }
        </div>
      </div>
      <div class="muted mono">${escapeHtml(credLine)}</div>
      <div class="row-gap muted">
        <span>默认模型: <code class="inline-code">${escapeHtml(p.default_model)}</code></span>
        <span>·</span>
        <span>月度预算参考: <span class="mono">${
          p.monthly_budget_usd > 0 ? formatUsd(p.monthly_budget_usd) : "不设上限"
        }</span></span>
      </div>
    </div>
  `;
}

function renderProfileForm(snap: Snapshot): string {
  const d = state.profileDraft;
  const isEdit = Boolean(d.id);
  const models = snap.catalog.models || [];
  const locations = snap.catalog.vertex_locations || [];
  const presetMatch = locations.some((l) => l.id === d.location);
  const saving = state.busyAction === "save-profile";
  const testingDraft = state.busyAction === "test:draft";

  const adcCmd = "gcloud auth application-default login";
  const enableCmd = `gcloud services enable aiplatform.googleapis.com${
    d.project.trim() ? ` --project ${d.project.trim()}` : ""
  }`;

  const vertexFields = `
    <div class="grid-2">
      <div class="field">
        <label>GCP Project ID</label>
        <input class="input mono" id="pf-project" type="text" value="${escapeHtml(
          d.project
        )}" placeholder="my-gcp-project-id" />
      </div>
      <div class="field">
        <label>Region (区域)</label>
        <select class="select" id="pf-location">
          ${locations
            .map(
              (loc) =>
                `<option value="${escapeHtml(loc.id)}" ${
                  presetMatch && d.location === loc.id ? "selected" : ""
                }>${escapeHtml(loc.label)}</option>`
            )
            .join("")}
          <option value="__custom__" ${!presetMatch ? "selected" : ""}>自定义 Region...</option>
        </select>
        ${
          !presetMatch
            ? `<input class="input mono" id="pf-custom-location" type="text" value="${escapeHtml(
                d.customLocation || d.location
              )}" placeholder="例如 europe-west1" style="margin-top:4px;" />`
            : ""
        }
      </div>
    </div>
    <div class="field">
      <label>认证方式 (Authentication)</label>
      <div class="row-gap">
        <label class="check-row">
          <input type="radio" name="pf-auth-type" value="adc" ${
            d.auth_type === "adc" ? "checked" : ""
          } />
          <span>gcloud ADC 本地默认凭证（推荐）</span>
        </label>
        <label class="check-row">
          <input type="radio" name="pf-auth-type" value="service_account" ${
            d.auth_type === "service_account" ? "checked" : ""
          } />
          <span>Service Account JSON 密钥文件</span>
        </label>
      </div>
    </div>
    ${
      d.auth_type === "service_account"
        ? `<div class="field">
            <label>Service Account JSON 路径</label>
            <input class="input mono" id="pf-sa-path" type="text" value="${escapeHtml(
              d.service_account_path
            )}" placeholder="/path/to/service-account.json" />
          </div>`
        : `<div class="stack" style="gap:6px;">
            <span class="muted">若尚未在本机登录或开启 API，可在终端执行：</span>
            <div class="cmd-box">
              <span>${escapeHtml(adcCmd)}</span>
              <button type="button" class="btn-mini" data-copy-text="${escapeHtml(
                adcCmd
              )}" data-copy-key="cmd-adc">${
            state.copiedKey === "cmd-adc"
              ? `${ICONS.check} 已复制`
              : `${ICONS.copy} 复制`
          }</button>
            </div>
            <div class="cmd-box">
              <span>${escapeHtml(enableCmd)}</span>
              <button type="button" class="btn-mini" data-copy-text="${escapeHtml(
                enableCmd
              )}" data-copy-key="cmd-enable">${
            state.copiedKey === "cmd-enable"
              ? `${ICONS.check} 已复制`
              : `${ICONS.copy} 复制`
          }</button>
            </div>
          </div>`
    }
  `;

  const studioFields = `
    <div class="field">
      <label>
        <span>Gemini API Key（仅存本地 secrets.json，0600 权限）</span>
        <button type="button" class="btn-mini" data-open-link="https://aistudio.google.com/apikey">${ICONS.external} 获取 API Key</button>
      </label>
      <input class="input mono" id="pf-api-key" type="password" value="${escapeHtml(
        d.api_key
      )}" placeholder="${
        isEdit ? "留空则保留当前已保存的 API Key" : "AIza..."
      }" autocomplete="off" />
      <span class="muted">${ICONS.shield} 支持 Google AI Studio Free Tier、按量付费账单或开发者促销赠金关联的 API Key。</span>
    </div>
  `;

  return `
    <div class="card stack">
      <div class="row-between">
        <strong style="font-size:13.5px;">${isEdit ? "编辑连接配置" : "新增连接配置"}</strong>
        <button type="button" class="btn-mini" id="btn-close-profile-form">取消</button>
      </div>

      <div class="field">
        <label>后端模式 (Backend Mode)</label>
        <div class="mode-segment">
          <button type="button" class="mode-seg-btn ${
            d.mode === "vertex_ai" ? "active-vertex" : ""
          }" data-form-mode="vertex_ai">
            ${ICONS.cloud} Vertex AI (Google Cloud)
          </button>
          <button type="button" class="mode-seg-btn ${
            d.mode === "ai_studio" ? "active-studio" : ""
          }" data-form-mode="ai_studio">
            ${ICONS.key} Google AI Studio (API Key)
          </button>
        </div>
      </div>

      <div class="grid-2">
        <div class="field">
          <label>配置名称 (Label)</label>
          <input class="input" id="pf-label" type="text" value="${escapeHtml(
            d.label
          )}" placeholder="${d.mode === "vertex_ai" ? "例如 Vertex AI" : "例如 Google AI Studio"}" />
        </div>
        <div class="field">
          <label>默认模型</label>
          <select class="select" id="pf-default-model">
            ${models
              .map(
                (m) =>
                  `<option value="${escapeHtml(m.id)}" ${
                    d.default_model === m.id ? "selected" : ""
                  }>${escapeHtml(m.label)} (${escapeHtml(m.id)})</option>`
              )
              .join("")}
          </select>
        </div>
      </div>

      ${d.mode === "vertex_ai" ? vertexFields : studioFields}

      <div class="field">
        <label>月度预算提醒 (USD，可选)</label>
        <div class="grid-2">
          <input class="input mono" id="pf-budget" type="number" min="0" step="1" value="${escapeHtml(
            d.monthly_budget_usd
          )}" placeholder="留空表示不设上限" />
          <div class="preset-row" style="align-items:center;">
            ${BUDGET_PRESETS.map(
              (bp) =>
                `<button type="button" class="preset-pill ${
                  d.monthly_budget_usd === bp.value ? "active" : ""
                }" data-budget-preset="${bp.value}">${escapeHtml(bp.label)}</button>`
            ).join("")}
          </div>
        </div>
      </div>

      <label class="switch-row">
        <span>保存后立即设为当前激活配置</span>
        <span class="switch">
          <input type="checkbox" id="pf-set-active" ${d.set_active ? "checked" : ""} />
          <span class="switch-slider"></span>
        </span>
      </label>

      <div class="row-gap">
        <button type="button" class="btn btn-primary" id="btn-save-profile" ${
          saving ? "disabled" : ""
        }>${ICONS.check} ${saving ? "保存中..." : "保存配置"}</button>
        <button type="button" class="btn" id="btn-test-draft" ${
          testingDraft ? "disabled" : ""
        }>${ICONS.bolt} ${testingDraft ? "测试中..." : "测试当前填写"}</button>
      </div>
    </div>
  `;
}

export function renderProfilesView(snap: Snapshot): string {
  const hints = snap.env_hints;
  const testRes = state.lastTestResult || snap.last_test || null;

  const testBannerHtml = testRes
    ? `<div class="test-banner ${testRes.ok ? "ok" : "fail"}">
        ${
          testRes.ok
            ? `<strong>连接测试成功</strong>（${testRes.latency_ms}ms）· 模式: ${escapeHtml(
                testRes.mode
              )} · 认证: ${escapeHtml(testRes.auth_info)}${
                testRes.project ? ` · Project: ${escapeHtml(testRes.project)}` : ""
              }${testRes.probe_model ? ` · 探测模型: ${escapeHtml(testRes.probe_model)}` : ""}${
                testRes.sample_models && testRes.sample_models.length
                  ? `<div class="muted" style="margin-top:3px;color:inherit;">可用示例模型: ${escapeHtml(
                      testRes.sample_models.join(", ")
                    )}</div>`
                  : ""
              }`
            : `<strong>连接测试失败</strong>：${escapeHtml(testRes.error || "未知错误")}`
        }
      </div>`
    : "";

  const envPills: string[] = [];
  envPills.push(
    hints.adc_file_exists
      ? `<span class="badge badge-ok">ADC 凭证就绪</span>`
      : `<span class="badge">未检测到 ADC 文件</span>`
  );
  if (hints.env_project) {
    envPills.push(`<span class="meta-pill mono">PROJECT=${escapeHtml(hints.env_project)}</span>`);
  }
  if (hints.has_env_gemini_key) {
    envPills.push(`<span class="badge badge-ok">检测到 GEMINI_API_KEY</span>`);
  }

  return `
    <div class="scroll-pane">
      <div class="container-narrow stack">
        <div class="row-between">
          <div>
            <strong style="font-size:14px;">配置与连接管理</strong>
            <div class="muted">在一个地方统一管理 Vertex AI 项目与 Google AI Studio API Key</div>
          </div>
          <div class="row-gap">
            <button type="button" class="btn btn-primary" data-new-profile="vertex_ai">${ICONS.plus} Vertex AI</button>
            <button type="button" class="btn btn-studio" data-new-profile="ai_studio">${ICONS.plus} AI Studio</button>
          </div>
        </div>

        <div class="env-strip">
          <span style="font-weight:600;">本机环境检测：</span>
          ${envPills.join("")}
        </div>

        ${testBannerHtml}
        ${state.profileFormOpen ? renderProfileForm(snap) : ""}

        ${
          snap.profiles.length > 0
            ? snap.profiles.map((p) => renderProfileCard(p)).join("")
            : `<div class="card muted">暂无保存的配置，点击右上角按钮即可添加 Vertex AI 或 Google AI Studio 连接。</div>`
        }
      </div>
    </div>
  `;
}
