import {
  App,
  applyDocumentTheme,
  applyHostStyleVariables,
} from "@modelcontextprotocol/ext-apps";

import { ICONS } from "./constants.js";
import {
  createEmptyProfileDraft,
  escapeHtml,
  formatUsd,
  isUserTyping,
  state,
} from "./store.js";
import type {
  ActiveTab,
  MediaChunkResponse,
  MediaJobView,
  MediaKind,
  PendingAttachment,
  ProfileMode,
  Snapshot,
  StreamJobView,
} from "./types.js";
import { renderMediaView } from "./views/media.js";
import { renderPlaygroundView } from "./views/playground.js";
import { renderProfilesView } from "./views/profiles.js";
import { renderUsageView } from "./views/usage.js";

const app = new App({ name: "Vertex Studio", version: "0.3.0" }, {});

function showToast(msg: string, type: "info" | "success" | "error" = "info"): void {
  state.toastMessage = msg;
  state.toastType = type;
  if (state.toastTimer !== null) window.clearTimeout(state.toastTimer);
  state.toastTimer = window.setTimeout(() => {
    state.toastMessage = null;
    if (!isUserTyping()) render();
  }, 5000);
  render();
}

async function copyText(text: string, key: string): Promise<void> {
  try {
    if (navigator.clipboard?.writeText) {
      await navigator.clipboard.writeText(text);
    } else {
      const ta = document.createElement("textarea");
      ta.value = text;
      ta.style.position = "fixed";
      ta.style.opacity = "0";
      document.body.appendChild(ta);
      ta.select();
      document.execCommand("copy");
      document.body.removeChild(ta);
    }
    state.copiedKey = key;
    if (state.copyTimer !== null) window.clearTimeout(state.copyTimer);
    state.copyTimer = window.setTimeout(() => {
      state.copiedKey = null;
      if (!isUserTyping()) render();
    }, 1800);
    render();
  } catch {
    showToast("复制失败，请手动选中复制", "error");
  }
}

function decodeB64Utf8(b64: string): string {
  return decodeURIComponent(escape(atob(b64)));
}

function syncVideoDraftToModel(snap: Snapshot, modelId: string): void {
  const models = snap.catalog.media?.video || [];
  const d = state.mediaVideoDraft;
  d.model = modelId;
  const info = models.find((m) => m.id === modelId);
  if (!info) return;

  const isOmni = modelId.includes("omni");
  const hasTransitionOrExtend =
    (Boolean(d.first_frame_media_id) && Boolean(d.last_frame_media_id)) ||
    Boolean(d.extend_media_id);
  const effectiveMax = isOmni && hasTransitionOrExtend ? 10 : info.max_duration;
  const clampedDur = Math.max(info.min_duration, Math.min(effectiveMax, d.duration_sec));
  d.duration_sec = clampedDur;

  if (info.aspect_ratios.length > 0 && !info.aspect_ratios.includes(d.aspect_ratio)) {
    d.aspect_ratio = info.aspect_ratios[0];
  }
  if (info.resolutions.length > 0 && !info.resolutions.includes(d.resolution)) {
    d.resolution = info.resolutions[0];
  }
}

function applySnapshot(snap: Snapshot, forceSyncConfig = false): void {
  state.snapshot = snap;
  if (snap.last_test) {
    state.lastTestResult = snap.last_test;
  }
  const sess = snap.active_session;
  if (
    sess &&
    (forceSyncConfig ||
      !state.configDirty ||
      state.lastSyncedSessionId !== sess.id)
  ) {
    state.configDraft = { ...sess.config };
    state.configDirty = false;
    state.lastSyncedSessionId = sess.id;
    const known = snap.catalog.models.some((m) => m.id === sess.config.model);
    state.customModelDraft = known ? "" : sess.config.model;
  }
  if (!state.mediaDirEditing && snap.media_output_dir) {
    state.mediaDirDraft = snap.media_output_dir;
  }
  const activeMode = snap.active_profile?.mode;
  const videoModels = snap.catalog.media?.video || [];
  if (activeMode && videoModels.length > 0 && !state.activeMediaJob) {
    const curVid = videoModels.find((m) => m.id === state.mediaVideoDraft.model);
    if (!curVid || !curVid.backends.includes(activeMode)) {
      const compat = videoModels.find((m) => m.backends.includes(activeMode));
      if (compat) {
        syncVideoDraftToModel(snap, compat.id);
      }
    }
  }
  if (snap.notice) {
    showToast(snap.notice, "success");
    return;
  }
  render();
}

function extractResultError(result: unknown): string {
  const res = result as {
    content?: Array<{ type?: string; text?: string }>;
    structuredContent?: { error?: string };
  };
  if (res?.structuredContent?.error) return res.structuredContent.error;
  const txt = res?.content?.find((c) => c.type === "text")?.text;
  return txt || "操作失败";
}

async function callTool(name: string, args: Record<string, unknown> = {}): Promise<unknown> {
  const res = await app.callServerTool({ name, arguments: args });
  if ((res as { isError?: boolean }).isError) {
    throw new Error(extractResultError(res));
  }
  return res;
}

function stopJobPolling(): void {
  if (state.pollTimer !== null) {
    window.clearInterval(state.pollTimer);
    state.pollTimer = null;
  }
}

async function pollActiveJob(): Promise<void> {
  const job = state.activeJob;
  if (!job || job.finished) {
    stopJobPolling();
    return;
  }
  try {
    const res = (await callTool("app_chat_job", {
      action: "poll",
      job_id: job.job_id,
    })) as { structuredContent?: StreamJobView };
    const view = res.structuredContent;
    if (!view) return;
    state.activeJob = view;
    if (view.finished) {
      stopJobPolling();
      state.pendingUserPrompt = null;
      state.pendingUserAttachments = [];
      if (view.snapshot) {
        applySnapshot(view.snapshot);
      }
      if (view.status === "error" && view.error) {
        showToast(view.error, "error");
        return;
      }
      render();
      scrollMessagesToBottom();
    } else {
      render();
      scrollMessagesToBottom();
    }
  } catch (err) {
    stopJobPolling();
    state.activeJob = null;
    state.pendingUserPrompt = null;
    showToast(err instanceof Error ? err.message : String(err), "error");
  }
}

function scrollMessagesToBottom(): void {
  const box = document.getElementById("messages-list");
  if (box) {
    box.scrollTop = box.scrollHeight;
  }
}

async function handleSendChat(): Promise<void> {
  const snap = state.snapshot;
  if (!snap || !snap.active_profile) {
    state.activeTab = "profiles";
    render();
    return;
  }
  const prompt = state.promptDraft.trim();
  if (!prompt && state.pendingAttachments.length === 0) {
    showToast("请输入提示词或添加文件后再发送", "error");
    return;
  }

  const attsToSend = [...state.pendingAttachments];
  state.pendingUserPrompt = prompt;
  state.pendingUserAttachments = attsToSend;
  state.promptDraft = "";
  state.pendingAttachments = [];

  try {
    const res = (await callTool("app_chat_job", {
      action: "start",
      prompt,
      session_id: snap.active_session_id,
      profile_id: snap.active_profile.id,
      attachments: attsToSend,
      config: state.configDraft,
    })) as { structuredContent?: StreamJobView };

    if (res.structuredContent) {
      state.activeJob = res.structuredContent;
      state.configDirty = false;
      render();
      scrollMessagesToBottom();
      stopJobPolling();
      state.pollTimer = window.setInterval(() => {
        void pollActiveJob();
      }, 260);
    }
  } catch (err) {
    state.pendingUserPrompt = null;
    state.pendingUserAttachments = [];
    state.promptDraft = prompt;
    state.pendingAttachments = attsToSend;
    showToast(err instanceof Error ? err.message : String(err), "error");
  }
}

async function handleStopChat(): Promise<void> {
  if (!state.activeJob) return;
  try {
    const res = (await callTool("app_chat_job", {
      action: "cancel",
      job_id: state.activeJob.job_id,
    })) as { structuredContent?: StreamJobView };
    stopJobPolling();
    state.activeJob = null;
    state.pendingUserPrompt = null;
    state.pendingUserAttachments = [];
    if (res.structuredContent?.snapshot) {
      applySnapshot(res.structuredContent.snapshot);
    } else {
      render();
    }
  } catch (err) {
    showToast(err instanceof Error ? err.message : String(err), "error");
  }
}

function stopMediaPolling(): void {
  if (state.mediaPollTimer !== null) {
    window.clearInterval(state.mediaPollTimer);
    state.mediaPollTimer = null;
  }
}

function decodeBase64Bytes(b64: string): Uint8Array {
  const bin = atob(b64);
  const out = new Uint8Array(bin.length);
  for (let i = 0; i < bin.length; i += 1) {
    out[i] = bin.charCodeAt(i);
  }
  return out;
}

async function loadMediaBlobUrl(mediaId: string): Promise<void> {
  if (!mediaId || state.mediaBlobUrls[mediaId] || state.loadingMediaIds[mediaId]) {
    return;
  }
  state.loadingMediaIds = { ...state.loadingMediaIds, [mediaId]: true };
  render();
  try {
    const parts: Uint8Array[] = [];
    let offset = 0;
    let totalBytes = 0;
    let mimeType = "application/octet-stream";

    for (let guard = 0; guard < 120; guard += 1) {
      const res = (await callTool("app_get_media_chunk", {
        media_id: mediaId,
        offset,
        chunk_size: 450000,
      })) as { structuredContent?: MediaChunkResponse };
      const chunk = res.structuredContent;
      if (!chunk) break;
      if (chunk.mime_type) mimeType = chunk.mime_type;
      if (chunk.chunk_base64) {
        const bytes = decodeBase64Bytes(chunk.chunk_base64);
        parts.push(bytes);
        totalBytes += bytes.byteLength;
      }
      if (chunk.done || chunk.next_offset <= offset) break;
      offset = chunk.next_offset;
    }

    const merged = new Uint8Array(totalBytes);
    let cursor = 0;
    for (const part of parts) {
      merged.set(part, cursor);
      cursor += part.byteLength;
    }
    const blob = new Blob([merged], { type: mimeType });
    const url = URL.createObjectURL(blob);
    state.mediaBlobUrls = { ...state.mediaBlobUrls, [mediaId]: url };
  } catch (err) {
    showToast(err instanceof Error ? err.message : String(err), "error");
  } finally {
    const nextLoading = { ...state.loadingMediaIds };
    delete nextLoading[mediaId];
    state.loadingMediaIds = nextLoading;
    render();
  }
}

async function pollMediaJob(): Promise<void> {
  const job = state.activeMediaJob;
  if (!job || job.finished) {
    stopMediaPolling();
    return;
  }
  try {
    const res = (await callTool("app_media_job", {
      action: "poll",
      job_id: job.job_id,
    })) as { structuredContent?: MediaJobView };
    const view = res.structuredContent;
    if (!view) return;
    state.activeMediaJob = view;
    if (view.finished) {
      stopMediaPolling();
      if (view.snapshot) {
        applySnapshot(view.snapshot);
      }
      if (view.status === "error" && view.error) {
        showToast(view.error, "error");
        return;
      }
      if (view.status === "done") {
        state.mediaInlineFiles = [];
        for (const item of view.items || []) {
          if (item.size_bytes <= 12 * 1024 * 1024) {
            void loadMediaBlobUrl(item.id);
          }
        }
        showToast("媒体生成完成，已保存到本地输出目录", "success");
      }
      render();
    } else {
      render();
    }
  } catch (err) {
    stopMediaPolling();
    state.activeMediaJob = null;
    showToast(err instanceof Error ? err.message : String(err), "error");
  }
}

async function handleStartMediaJob(): Promise<void> {
  const snap = state.snapshot;
  if (!snap || !snap.active_profile) {
    state.activeTab = "profiles";
    render();
    return;
  }
  const kind: MediaKind = state.mediaSubTab;
  let prompt = "";
  let model = "";
  let params: Record<string, unknown> = {};
  let firstFrameId = "";
  let lastFrameId = "";
  let extendId = "";

  if (kind === "image") {
    prompt = state.mediaImageDraft.prompt.trim();
    model = state.mediaImageDraft.model;
    params = {
      aspect_ratio: state.mediaImageDraft.aspect_ratio,
      image_size: state.mediaImageDraft.image_size,
    };
  } else if (kind === "video") {
    prompt = state.mediaVideoDraft.prompt.trim();
    model = state.mediaVideoDraft.model;
    params = {
      aspect_ratio: state.mediaVideoDraft.aspect_ratio,
      resolution: state.mediaVideoDraft.resolution,
      duration_sec: state.mediaVideoDraft.duration_sec,
      generate_audio: state.mediaVideoDraft.generate_audio,
    };
    firstFrameId = state.mediaVideoDraft.first_frame_media_id;
    lastFrameId = state.mediaVideoDraft.last_frame_media_id;
    extendId = state.mediaVideoDraft.extend_media_id;
  } else {
    prompt = state.mediaMusicDraft.prompt.trim();
    model = state.mediaMusicDraft.model;
    params = {};
  }

  if (!prompt && !(kind === "video" && (firstFrameId || extendId))) {
    showToast("请输入生成提示词后再开始创作", "error");
    return;
  }

  try {
    const res = (await callTool("app_media_job", {
      action: "start",
      kind,
      prompt,
      model,
      profile_id: snap.active_profile.id,
      params,
      reference_media_ids: state.mediaRefIds,
      first_frame_media_id: firstFrameId,
      last_frame_media_id: lastFrameId,
      extend_media_id: extendId,
      inline_files: state.mediaInlineFiles,
    })) as { structuredContent?: MediaJobView };
    if (res.structuredContent) {
      state.activeMediaJob = res.structuredContent;
      render();
      stopMediaPolling();
      state.mediaPollTimer = window.setInterval(() => {
        void pollMediaJob();
      }, 2500);
    }
  } catch (err) {
    showToast(err instanceof Error ? err.message : String(err), "error");
  }
}

async function handleStopMediaJob(): Promise<void> {
  if (!state.activeMediaJob) return;
  try {
    const res = (await callTool("app_media_job", {
      action: "cancel",
      job_id: state.activeMediaJob.job_id,
    })) as { structuredContent?: MediaJobView };
    stopMediaPolling();
    state.activeMediaJob = null;
    if (res.structuredContent?.snapshot) {
      applySnapshot(res.structuredContent.snapshot);
    } else {
      render();
    }
  } catch (err) {
    showToast(err instanceof Error ? err.message : String(err), "error");
  }
}

function readMediaRefFiles(files: FileList): void {
  const maxBytes = 12 * 1024 * 1024;
  Array.from(files).forEach((file) => {
    if (file.size > maxBytes) {
      showToast(`参考文件 ${file.name} 超过 12 MB 上限`, "error");
      return;
    }
    const reader = new FileReader();
    reader.onload = () => {
      const result = String(reader.result || "");
      const comma = result.indexOf(",");
      const b64 = comma >= 0 ? result.slice(comma + 1) : result;
      const att: PendingAttachment = {
        name: file.name,
        mime_type: file.type || "application/octet-stream",
        size_bytes: file.size,
        data_base64: b64,
      };
      state.mediaInlineFiles = [...state.mediaInlineFiles, att];
      render();
    };
    reader.readAsDataURL(file);
  });
}

async function handleSwitchProfile(profileRef: string): Promise<void> {
  try {
    const res = (await callTool("vertex_switch_profile", {
      profile: profileRef,
    })) as { structuredContent?: Snapshot };
    if (res.structuredContent) {
      applySnapshot(res.structuredContent, false);
    }
  } catch (err) {
    showToast(err instanceof Error ? err.message : String(err), "error");
  }
}

async function handleSaveProfile(): Promise<void> {
  const d = state.profileDraft;
  const resolvedLocation =
    d.location === "__custom__" ? d.customLocation.trim() || "global" : d.location;
  const budgetStr = d.monthly_budget_usd.trim();
  const budgetVal = budgetStr === "" ? 0 : Number(budgetStr);
  state.busyAction = "save-profile";
  render();
  try {
    const res = (await callTool("app_save_profile", {
      profile_id: d.id,
      label: d.label.trim() || (d.mode === "vertex_ai" ? "Vertex AI" : "Google AI Studio"),
      mode: d.mode,
      project: d.project.trim(),
      location: resolvedLocation,
      auth_type: d.auth_type,
      service_account_path: d.service_account_path.trim(),
      api_key: d.api_key,
      default_model: d.default_model,
      monthly_budget_usd: Number.isFinite(budgetVal) && budgetVal >= 0 ? budgetVal : 0,
      set_active: d.set_active,
    })) as { structuredContent?: Snapshot };
    state.profileFormOpen = false;
    state.busyAction = null;
    if (res.structuredContent) {
      applySnapshot(res.structuredContent, true);
    }
  } catch (err) {
    state.busyAction = null;
    showToast(err instanceof Error ? err.message : String(err), "error");
  }
}

async function handleTestProfile(profileId: string): Promise<void> {
  state.busyAction = `test:${profileId || "draft"}`;
  render();
  try {
    const args: Record<string, unknown> = profileId
      ? { profile_id: profileId }
      : {
          profile_id: state.profileDraft.id,
          mode: state.profileDraft.mode,
          project: state.profileDraft.project.trim(),
          location:
            state.profileDraft.location === "__custom__"
              ? state.profileDraft.customLocation.trim() || "global"
              : state.profileDraft.location,
          auth_type: state.profileDraft.auth_type,
          service_account_path: state.profileDraft.service_account_path.trim(),
          api_key: state.profileDraft.api_key,
          default_model: state.profileDraft.default_model,
        };
    const res = (await callTool("app_test_profile", args)) as {
      structuredContent?: Snapshot;
    };
    state.busyAction = null;
    if (res.structuredContent) {
      state.lastTestResult = res.structuredContent.last_test || null;
      applySnapshot(res.structuredContent);
    }
  } catch (err) {
    state.busyAction = null;
    showToast(err instanceof Error ? err.message : String(err), "error");
  }
}

function readFilesAsAttachments(files: FileList): void {
  const maxBytes = 12 * 1024 * 1024;
  Array.from(files).forEach((file) => {
    if (file.size > maxBytes) {
      showToast(`文件 ${file.name} 超过 12 MB 上限`, "error");
      return;
    }
    const reader = new FileReader();
    reader.onload = () => {
      const result = String(reader.result || "");
      const comma = result.indexOf(",");
      const b64 = comma >= 0 ? result.slice(comma + 1) : result;
      const att: PendingAttachment = {
        name: file.name,
        mime_type: file.type || "application/octet-stream",
        size_bytes: file.size,
        data_base64: b64,
      };
      state.pendingAttachments = [...state.pendingAttachments, att];
      render();
    };
    reader.readAsDataURL(file);
  });
}

function renderTopbar(snap: Snapshot | null): string {
  const profiles = snap?.profiles || [];
  const active = snap?.active_profile;
  const spend = snap?.usage?.totals?.estimated_cost_usd ?? 0;
  const budget = active?.monthly_budget_usd ?? 0;
  const spendLabel =
    budget > 0 ? `${formatUsd(spend)} / ${formatUsd(budget)}` : `本月 ${formatUsd(spend)}`;

  const switcherHtml =
    profiles.length > 0
      ? `<select class="profile-select" id="topbar-profile-select" title="切换 Vertex AI / AI Studio 配置">
          ${profiles
            .map(
              (p) =>
                `<option value="${escapeHtml(p.id)}" ${
                  p.is_active ? "selected" : ""
                }>${p.mode === "ai_studio" ? "[AI Studio]" : "[Vertex]"} ${escapeHtml(
                  p.label
                )}</option>`
            )
            .join("")}
        </select>`
      : `<span class="badge badge-warn">未配置</span>`;

  return `
    <header class="header-wrap">
      <div class="topbar">
        <div class="brand-group">
          ${ICONS.logo}
          <div class="brand-meta">
            <span class="brand-title">Vertex Studio</span>
            <span class="brand-sub">Vertex AI · AI Studio 工作台</span>
          </div>
        </div>
        <div class="topbar-right">
          ${switcherHtml}
          <button type="button" class="spend-pill" id="topbar-spend-pill" title="查看本月用量与估算费用">${spendLabel}</button>
        </div>
      </div>

      <nav class="tab-bar" aria-label="主导航">
        <button type="button" class="tab-btn ${
          state.activeTab === "playground" ? "active" : ""
        }" data-tab="playground">${ICONS.sparkles} Playground</button>
        <button type="button" class="tab-btn ${
          state.activeTab === "media" ? "active" : ""
        }" data-tab="media">${ICONS.film} 媒体创作</button>
        <button type="button" class="tab-btn ${
          state.activeTab === "profiles" ? "active" : ""
        }" data-tab="profiles">${ICONS.sliders} 配置与连接 ${
          profiles.length > 0 ? `<span class="tab-count">${profiles.length}</span>` : ""
        }</button>
        <button type="button" class="tab-btn ${
          state.activeTab === "usage" ? "active" : ""
        }" data-tab="usage">${ICONS.chart} 用量与账单</button>
      </nav>
    </header>
  `;
}

function bindEvents(root: HTMLElement): void {
  root.querySelectorAll<HTMLButtonElement>("[data-tab]").forEach((btn) => {
    btn.addEventListener("click", () => {
      state.activeTab = (btn.dataset.tab as ActiveTab) || "playground";
      render();
    });
  });

  document.getElementById("topbar-spend-pill")?.addEventListener("click", () => {
    state.activeTab = "usage";
    render();
  });

  document
    .getElementById("topbar-profile-select")
    ?.addEventListener("change", (ev) => {
      const val = (ev.target as HTMLSelectElement).value;
      if (val) void handleSwitchProfile(val);
    });

  document.getElementById("btn-dismiss-toast")?.addEventListener("click", () => {
    state.toastMessage = null;
    render();
  });

  // Copy helpers
  root.querySelectorAll<HTMLButtonElement>("[data-copy-b64]").forEach((btn) => {
    btn.addEventListener("click", () => {
      const b64 = btn.dataset.copyB64 || "";
      const key = btn.dataset.copyKey || "copy";
      if (b64) void copyText(decodeB64Utf8(b64), key);
    });
  });

  root.querySelectorAll<HTMLButtonElement>("[data-copy-text]").forEach((btn) => {
    btn.addEventListener("click", () => {
      const txt = btn.dataset.copyText || "";
      const key = btn.dataset.copyKey || "copy";
      if (txt) void copyText(txt, key);
    });
  });

  root.querySelectorAll<HTMLButtonElement>("[data-open-link]").forEach((btn) => {
    btn.addEventListener("click", () => {
      const url = btn.dataset.openLink;
      if (url && state.capabilities.canOpenLinks) {
        void app.openLink({ url });
      }
    });
  });

  // Antigravity host conversation bridges
  root.querySelectorAll<HTMLButtonElement>("[data-attach-context]").forEach((btn) => {
    btn.addEventListener("click", async () => {
      const b64 = btn.dataset.attachContext || "";
      if (!b64 || !state.capabilities.canUpdateContext) return;
      const text = decodeB64Utf8(b64);
      try {
        await app.updateModelContext({
          content: [
            {
              type: "text",
              text,
              _meta: { "com.google.antigravity/ui": { label: "Vertex Studio 回复" } },
            },
          ],
        });
        showToast("已将内容附带到下一次 Antigravity 对话", "success");
      } catch (err) {
        showToast(err instanceof Error ? err.message : String(err), "error");
      }
    });
  });

  root.querySelectorAll<HTMLButtonElement>("[data-send-main]").forEach((btn) => {
    btn.addEventListener("click", async () => {
      const b64 = btn.dataset.sendMain || "";
      if (!b64 || !state.capabilities.canMessage) return;
      const text = decodeB64Utf8(b64);
      try {
        await app.sendMessage({
          role: "user",
          content: [{ type: "text", text }],
        });
        showToast("已发送到当前 Antigravity 对话", "success");
      } catch (err) {
        showToast(err instanceof Error ? err.message : String(err), "error");
      }
    });
  });

  // Quick setup from onboarding
  root.querySelectorAll<HTMLButtonElement>("[data-quick-setup]").forEach((btn) => {
    btn.addEventListener("click", () => {
      const mode = (btn.dataset.quickSetup as ProfileMode) || "vertex_ai";
      state.activeTab = "profiles";
      state.profileFormOpen = true;
      state.profileDraft = createEmptyProfileDraft(mode);
      const hints = state.snapshot?.env_hints;
      if (mode === "vertex_ai" && hints?.env_project) {
        state.profileDraft.project = hints.env_project;
      }
      render();
    });
  });

  // Starter prompt chips
  root.querySelectorAll<HTMLButtonElement>("[data-starter-b64]").forEach((btn) => {
    btn.addEventListener("click", () => {
      const b64 = btn.dataset.starterB64 || "";
      if (!b64) return;
      state.promptDraft = decodeB64Utf8(b64);
      render();
      const ta = document.getElementById("prompt-input") as HTMLTextAreaElement | null;
      if (ta) {
        ta.focus();
        ta.setSelectionRange(ta.value.length, ta.value.length);
      }
    });
  });

  // Playground bindings
  document.getElementById("session-select")?.addEventListener("change", (ev) => {
    const sid = (ev.target as HTMLSelectElement).value;
    if (!sid) return;
    void (async () => {
      try {
        const res = (await callTool("app_manage_session", {
          action: "select",
          session_id: sid,
        })) as { structuredContent?: Snapshot };
        if (res.structuredContent) applySnapshot(res.structuredContent, true);
      } catch (err) {
        showToast(err instanceof Error ? err.message : String(err), "error");
      }
    })();
  });

  document.getElementById("btn-new-session")?.addEventListener("click", () => {
    void (async () => {
      try {
        const res = (await callTool("app_manage_session", {
          action: "create",
        })) as { structuredContent?: Snapshot };
        if (res.structuredContent) applySnapshot(res.structuredContent, true);
      } catch (err) {
        showToast(err instanceof Error ? err.message : String(err), "error");
      }
    })();
  });

  document.getElementById("btn-clear-session")?.addEventListener("click", () => {
    void (async () => {
      try {
        const res = (await callTool("app_manage_session", {
          action: "clear",
          session_id: state.snapshot?.active_session_id || "",
        })) as { structuredContent?: Snapshot };
        if (res.structuredContent) applySnapshot(res.structuredContent, false);
      } catch (err) {
        showToast(err instanceof Error ? err.message : String(err), "error");
      }
    })();
  });

  const toggleParams = () => {
    state.showParams = !state.showParams;
    render();
  };
  document.getElementById("btn-toggle-params")?.addEventListener("click", toggleParams);
  document.getElementById("btn-model-chip")?.addEventListener("click", toggleParams);

  document.getElementById("cfg-model")?.addEventListener("change", (ev) => {
    const val = (ev.target as HTMLSelectElement).value;
    if (val === "__custom__") {
      state.configDraft.model = state.customModelDraft || "gemini-3.8-flash";
    } else {
      state.configDraft.model = val;
    }
    state.configDirty = true;
    render();
  });

  document.getElementById("cfg-custom-model")?.addEventListener("input", (ev) => {
    const val = (ev.target as HTMLInputElement).value;
    state.customModelDraft = val;
    state.configDraft.model = val.trim() || "gemini-4-hydrogen";
    state.configDirty = true;
  });

  document.getElementById("cfg-system")?.addEventListener("input", (ev) => {
    state.configDraft.system_instruction = (ev.target as HTMLTextAreaElement).value;
    state.configDirty = true;
  });

  document.getElementById("cfg-thinking")?.addEventListener("change", (ev) => {
    state.configDraft.thinking_level = (ev.target as HTMLSelectElement).value;
    state.configDirty = true;
  });

  document.getElementById("cfg-max-tokens")?.addEventListener("input", (ev) => {
    const n = Number((ev.target as HTMLInputElement).value);
    if (Number.isFinite(n) && n > 0) {
      state.configDraft.max_output_tokens = n;
      state.configDirty = true;
    }
  });

  document.getElementById("cfg-temp")?.addEventListener("input", (ev) => {
    state.configDraft.temperature = Number((ev.target as HTMLInputElement).value);
    state.configDirty = true;
    render();
  });

  document.getElementById("cfg-top-p")?.addEventListener("input", (ev) => {
    state.configDraft.top_p = Number((ev.target as HTMLInputElement).value);
    state.configDirty = true;
    render();
  });

  document.getElementById("cfg-include-thoughts")?.addEventListener("change", (ev) => {
    state.configDraft.include_thoughts = (ev.target as HTMLInputElement).checked;
    state.configDirty = true;
  });

  document.getElementById("cfg-google-search")?.addEventListener("change", (ev) => {
    state.configDraft.google_search = (ev.target as HTMLInputElement).checked;
    state.configDirty = true;
  });

  document.getElementById("cfg-json-mode")?.addEventListener("change", (ev) => {
    state.configDraft.json_mode = (ev.target as HTMLInputElement).checked;
    state.configDirty = true;
    render();
  });

  document.getElementById("cfg-json-schema")?.addEventListener("input", (ev) => {
    state.configDraft.response_schema = (ev.target as HTMLTextAreaElement).value;
    state.configDirty = true;
  });

  document.getElementById("btn-save-params")?.addEventListener("click", () => {
    void (async () => {
      try {
        const res = (await callTool("app_manage_session", {
          action: "update_config",
          session_id: state.snapshot?.active_session_id || "",
          config: state.configDraft,
        })) as { structuredContent?: Snapshot };
        state.configDirty = false;
        if (res.structuredContent) applySnapshot(res.structuredContent, true);
        showToast("已保存当前会话参数", "success");
      } catch (err) {
        showToast(err instanceof Error ? err.message : String(err), "error");
      }
    })();
  });

  document.getElementById("btn-attach-file")?.addEventListener("click", () => {
    document.getElementById("file-picker")?.click();
  });

  document.getElementById("file-picker")?.addEventListener("change", (ev) => {
    const files = (ev.target as HTMLInputElement).files;
    if (files && files.length > 0) readFilesAsAttachments(files);
  });

  root.querySelectorAll<HTMLButtonElement>("[data-remove-att]").forEach((btn) => {
    btn.addEventListener("click", () => {
      const idx = Number(btn.dataset.removeAtt);
      state.pendingAttachments = state.pendingAttachments.filter((_, i) => i !== idx);
      render();
    });
  });

  const promptEl = document.getElementById("prompt-input") as HTMLTextAreaElement | null;
  promptEl?.addEventListener("input", () => {
    state.promptDraft = promptEl.value;
  });
  promptEl?.addEventListener("keydown", (ev) => {
    if ((ev.metaKey || ev.ctrlKey) && ev.key === "Enter") {
      ev.preventDefault();
      void handleSendChat();
    }
  });

  document.getElementById("btn-send-chat")?.addEventListener("click", () => {
    void handleSendChat();
  });

  document.getElementById("btn-stop-chat")?.addEventListener("click", () => {
    void handleStopChat();
  });

  // Profiles bindings
  root.querySelectorAll<HTMLButtonElement>("[data-new-profile]").forEach((btn) => {
    btn.addEventListener("click", () => {
      const mode = (btn.dataset.newProfile as ProfileMode) || "vertex_ai";
      state.profileFormOpen = true;
      state.profileDraft = createEmptyProfileDraft(mode);
      const hints = state.snapshot?.env_hints;
      if (mode === "vertex_ai" && hints?.env_project) {
        state.profileDraft.project = hints.env_project;
      }
      render();
    });
  });

  document.getElementById("btn-close-profile-form")?.addEventListener("click", () => {
    state.profileFormOpen = false;
    render();
  });

  root.querySelectorAll<HTMLButtonElement>("[data-edit-profile]").forEach((btn) => {
    btn.addEventListener("click", () => {
      const pid = btn.dataset.editProfile;
      const prof = state.snapshot?.profiles.find((p) => p.id === pid);
      if (!prof) return;
      const presetMatch = (state.snapshot?.catalog.vertex_locations || []).some(
        (l) => l.id === prof.location
      );
      state.profileFormOpen = true;
      state.profileDraft = {
        id: prof.id,
        label: prof.label,
        mode: prof.mode,
        project: prof.project,
        location: presetMatch ? prof.location : "__custom__",
        customLocation: presetMatch ? "" : prof.location,
        auth_type: prof.auth_type,
        service_account_path: prof.service_account_path,
        api_key: "",
        default_model: prof.default_model,
        monthly_budget_usd:
          prof.monthly_budget_usd > 0 ? String(prof.monthly_budget_usd) : "",
        set_active: prof.is_active,
      };
      render();
    });
  });

  root.querySelectorAll<HTMLButtonElement>("[data-activate-profile]").forEach((btn) => {
    btn.addEventListener("click", () => {
      const pid = btn.dataset.activateProfile;
      if (pid) void handleSwitchProfile(pid);
    });
  });

  root.querySelectorAll<HTMLButtonElement>("[data-test-profile]").forEach((btn) => {
    btn.addEventListener("click", () => {
      const pid = btn.dataset.testProfile || "";
      if (pid) void handleTestProfile(pid);
    });
  });

  root.querySelectorAll<HTMLButtonElement>("[data-ask-del-profile]").forEach((btn) => {
    btn.addEventListener("click", () => {
      state.confirmDeleteProfileId = btn.dataset.askDelProfile || null;
      render();
    });
  });

  root.querySelectorAll<HTMLButtonElement>("[data-cancel-del-profile]").forEach((btn) => {
    btn.addEventListener("click", () => {
      state.confirmDeleteProfileId = null;
      render();
    });
  });

  root.querySelectorAll<HTMLButtonElement>("[data-confirm-del-profile]").forEach((btn) => {
    btn.addEventListener("click", () => {
      const pid = btn.dataset.confirmDelProfile;
      if (!pid) return;
      void (async () => {
        try {
          const res = (await callTool("app_delete_profile", {
            profile_id: pid,
          })) as { structuredContent?: Snapshot };
          state.confirmDeleteProfileId = null;
          if (res.structuredContent) applySnapshot(res.structuredContent, false);
        } catch (err) {
          showToast(err instanceof Error ? err.message : String(err), "error");
        }
      })();
    });
  });

  root.querySelectorAll<HTMLButtonElement>("[data-form-mode]").forEach((btn) => {
    btn.addEventListener("click", () => {
      const mode = (btn.dataset.formMode as ProfileMode) || "vertex_ai";
      state.profileDraft.mode = mode;
      if (!state.profileDraft.id) {
        const curLabel = state.profileDraft.label.trim();
        if (!curLabel || curLabel === "Vertex AI" || curLabel === "Google AI Studio") {
          state.profileDraft.label =
            mode === "vertex_ai" ? "Vertex AI" : "Google AI Studio";
        }
      }
      render();
    });
  });

  root.querySelectorAll<HTMLButtonElement>("[data-budget-preset]").forEach((btn) => {
    btn.addEventListener("click", () => {
      state.profileDraft.monthly_budget_usd = btn.dataset.budgetPreset ?? "";
      render();
    });
  });

  document.getElementById("pf-label")?.addEventListener("input", (ev) => {
    state.profileDraft.label = (ev.target as HTMLInputElement).value;
  });

  document.getElementById("pf-project")?.addEventListener("input", (ev) => {
    state.profileDraft.project = (ev.target as HTMLInputElement).value;
  });

  document.getElementById("pf-location")?.addEventListener("change", (ev) => {
    const val = (ev.target as HTMLSelectElement).value;
    state.profileDraft.location = val;
    render();
  });

  document.getElementById("pf-custom-location")?.addEventListener("input", (ev) => {
    state.profileDraft.customLocation = (ev.target as HTMLInputElement).value;
  });

  root.querySelectorAll<HTMLInputElement>('input[name="pf-auth-type"]').forEach((el) => {
    el.addEventListener("change", () => {
      if (el.checked) {
        state.profileDraft.auth_type = el.value as "adc" | "service_account";
        render();
      }
    });
  });

  document.getElementById("pf-sa-path")?.addEventListener("input", (ev) => {
    state.profileDraft.service_account_path = (ev.target as HTMLInputElement).value;
  });

  document.getElementById("pf-api-key")?.addEventListener("input", (ev) => {
    state.profileDraft.api_key = (ev.target as HTMLInputElement).value;
  });

  document.getElementById("pf-default-model")?.addEventListener("change", (ev) => {
    state.profileDraft.default_model = (ev.target as HTMLSelectElement).value;
  });

  document.getElementById("pf-budget")?.addEventListener("input", (ev) => {
    state.profileDraft.monthly_budget_usd = (ev.target as HTMLInputElement).value;
  });

  document.getElementById("pf-set-active")?.addEventListener("change", (ev) => {
    state.profileDraft.set_active = (ev.target as HTMLInputElement).checked;
  });

  document.getElementById("btn-save-profile")?.addEventListener("click", () => {
    void handleSaveProfile();
  });

  document.getElementById("btn-test-draft")?.addEventListener("click", () => {
    void handleTestProfile("");
  });

  // Media Studio bindings
  root.querySelectorAll<HTMLButtonElement>("[data-media-subtab]").forEach((btn) => {
    btn.addEventListener("click", () => {
      state.mediaSubTab = (btn.dataset.mediaSubtab as MediaKind) || "image";
      render();
    });
  });

  document.getElementById("media-img-model")?.addEventListener("change", (ev) => {
    state.mediaImageDraft.model = (ev.target as HTMLSelectElement).value;
    render();
  });
  document.getElementById("media-img-ratio")?.addEventListener("change", (ev) => {
    state.mediaImageDraft.aspect_ratio = (ev.target as HTMLSelectElement).value;
  });
  document.getElementById("media-img-size")?.addEventListener("change", (ev) => {
    state.mediaImageDraft.image_size = (ev.target as HTMLSelectElement).value;
  });

  document.getElementById("media-vid-model")?.addEventListener("change", (ev) => {
    const val = (ev.target as HTMLSelectElement).value;
    if (state.snapshot) syncVideoDraftToModel(state.snapshot, val);
    else state.mediaVideoDraft.model = val;
    render();
  });
  document.getElementById("media-vid-ratio")?.addEventListener("change", (ev) => {
    state.mediaVideoDraft.aspect_ratio = (ev.target as HTMLSelectElement).value;
  });
  document.getElementById("media-vid-res")?.addEventListener("change", (ev) => {
    state.mediaVideoDraft.resolution = (ev.target as HTMLSelectElement).value;
  });
  document.getElementById("media-vid-dur")?.addEventListener("change", (ev) => {
    state.mediaVideoDraft.duration_sec = Number((ev.target as HTMLSelectElement).value);
  });
  document.getElementById("media-vid-audio")?.addEventListener("change", (ev) => {
    state.mediaVideoDraft.generate_audio = (ev.target as HTMLInputElement).checked;
  });

  document.getElementById("media-mus-model")?.addEventListener("change", (ev) => {
    state.mediaMusicDraft.model = (ev.target as HTMLSelectElement).value;
    render();
  });

  const mediaPromptEl = document.getElementById("media-prompt-input") as HTMLTextAreaElement | null;
  mediaPromptEl?.addEventListener("input", () => {
    const val = mediaPromptEl.value;
    if (state.mediaSubTab === "image") state.mediaImageDraft.prompt = val;
    else if (state.mediaSubTab === "video") state.mediaVideoDraft.prompt = val;
    else state.mediaMusicDraft.prompt = val;
  });
  mediaPromptEl?.addEventListener("keydown", (ev) => {
    if ((ev.metaKey || ev.ctrlKey) && ev.key === "Enter") {
      ev.preventDefault();
      void handleStartMediaJob();
    }
  });

  root.querySelectorAll<HTMLButtonElement>("[data-media-starter]").forEach((btn) => {
    btn.addEventListener("click", () => {
      const b64 = btn.dataset.mediaStarter || "";
      if (!b64) return;
      const text = decodeB64Utf8(b64);
      if (state.mediaSubTab === "image") state.mediaImageDraft.prompt = text;
      else if (state.mediaSubTab === "video") state.mediaVideoDraft.prompt = text;
      else state.mediaMusicDraft.prompt = text;
      render();
      const ta = document.getElementById("media-prompt-input") as HTMLTextAreaElement | null;
      if (ta) {
        ta.focus();
        ta.setSelectionRange(ta.value.length, ta.value.length);
      }
    });
  });

  document.getElementById("btn-edit-media-dir")?.addEventListener("click", () => {
    state.mediaDirEditing = true;
    state.mediaDirDraft = state.snapshot?.media_output_dir || state.mediaDirDraft;
    render();
  });
  document.getElementById("media-dir-input")?.addEventListener("input", (ev) => {
    state.mediaDirDraft = (ev.target as HTMLInputElement).value;
  });
  document.getElementById("btn-cancel-media-dir")?.addEventListener("click", () => {
    state.mediaDirEditing = false;
    render();
  });
  document.getElementById("btn-save-media-dir")?.addEventListener("click", () => {
    const dir = state.mediaDirDraft.trim();
    if (!dir) {
      showToast("输出目录不能为空", "error");
      return;
    }
    void (async () => {
      try {
        const res = (await callTool("app_set_media_dir", {
          output_dir: dir,
        })) as { structuredContent?: Snapshot };
        state.mediaDirEditing = false;
        if (res.structuredContent) applySnapshot(res.structuredContent, false);
        showToast("已更新本地媒体保存目录", "success");
      } catch (err) {
        showToast(err instanceof Error ? err.message : String(err), "error");
      }
    })();
  });

  document.getElementById("btn-attach-media-ref")?.addEventListener("click", () => {
    document.getElementById("media-ref-picker")?.click();
  });
  document.getElementById("media-ref-picker")?.addEventListener("change", (ev) => {
    const files = (ev.target as HTMLInputElement).files;
    if (files && files.length > 0) readMediaRefFiles(files);
  });

  root.querySelectorAll<HTMLButtonElement>("[data-remove-inline-media]").forEach((btn) => {
    btn.addEventListener("click", () => {
      const idx = Number(btn.dataset.removeInlineMedia);
      state.mediaInlineFiles = state.mediaInlineFiles.filter((_, i) => i !== idx);
      render();
    });
  });

  root.querySelectorAll<HTMLButtonElement>("[data-clear-slot]").forEach((btn) => {
    btn.addEventListener("click", () => {
      const slot = btn.dataset.clearSlot;
      if (slot === "first_frame") state.mediaVideoDraft.first_frame_media_id = "";
      else if (slot === "last_frame") state.mediaVideoDraft.last_frame_media_id = "";
      else if (slot === "extend") state.mediaVideoDraft.extend_media_id = "";
      render();
    });
  });

  root.querySelectorAll<HTMLButtonElement>("[data-remove-ref-id]").forEach((btn) => {
    btn.addEventListener("click", () => {
      const mid = btn.dataset.removeRefId || "";
      state.mediaRefIds = state.mediaRefIds.filter((id) => id !== mid);
      render();
    });
  });

  document.getElementById("btn-media-generate")?.addEventListener("click", () => {
    void handleStartMediaJob();
  });
  document.getElementById("btn-media-stop")?.addEventListener("click", () => {
    void handleStopMediaJob();
  });

  root.querySelectorAll<HTMLButtonElement>("[data-load-media]").forEach((btn) => {
    btn.addEventListener("click", () => {
      const mid = btn.dataset.loadMedia || "";
      if (mid) void loadMediaBlobUrl(mid);
    });
  });

  root.querySelectorAll<HTMLButtonElement>("[data-set-first-frame]").forEach((btn) => {
    btn.addEventListener("click", () => {
      const mid = btn.dataset.setFirstFrame || "";
      if (!mid) return;
      state.mediaSubTab = "video";
      state.mediaVideoDraft.first_frame_media_id = mid;
      render();
    });
  });

  root.querySelectorAll<HTMLButtonElement>("[data-set-last-frame]").forEach((btn) => {
    btn.addEventListener("click", () => {
      const mid = btn.dataset.setLastFrame || "";
      if (!mid) return;
      state.mediaSubTab = "video";
      state.mediaVideoDraft.last_frame_media_id = mid;
      if (state.snapshot) syncVideoDraftToModel(state.snapshot, state.mediaVideoDraft.model);
      render();
    });
  });

  root.querySelectorAll<HTMLButtonElement>("[data-add-ref-media]").forEach((btn) => {
    btn.addEventListener("click", () => {
      const mid = btn.dataset.addRefMedia || "";
      if (!mid) return;
      if (!state.mediaRefIds.includes(mid)) {
        state.mediaRefIds = [...state.mediaRefIds, mid];
      }
      render();
    });
  });

  root.querySelectorAll<HTMLButtonElement>("[data-music-from-image]").forEach((btn) => {
    btn.addEventListener("click", () => {
      const mid = btn.dataset.musicFromImage || "";
      if (!mid) return;
      state.mediaSubTab = "music";
      if (!state.mediaRefIds.includes(mid)) {
        state.mediaRefIds = [...state.mediaRefIds, mid];
      }
      render();
    });
  });

  root.querySelectorAll<HTMLButtonElement>("[data-extend-video]").forEach((btn) => {
    btn.addEventListener("click", () => {
      const mid = btn.dataset.extendVideo || "";
      if (!mid) return;
      state.mediaSubTab = "video";
      state.mediaVideoDraft.extend_media_id = mid;
      if (state.snapshot) syncVideoDraftToModel(state.snapshot, state.mediaVideoDraft.model);
      render();
    });
  });

  root.querySelectorAll<HTMLButtonElement>("[data-ask-del-media]").forEach((btn) => {
    btn.addEventListener("click", () => {
      state.confirmDeleteMediaId = btn.dataset.askDelMedia || null;
      render();
    });
  });
  root.querySelectorAll<HTMLButtonElement>("[data-cancel-del-media]").forEach((btn) => {
    btn.addEventListener("click", () => {
      state.confirmDeleteMediaId = null;
      render();
    });
  });
  root.querySelectorAll<HTMLButtonElement>("[data-confirm-del-media]").forEach((btn) => {
    btn.addEventListener("click", () => {
      const mid = btn.dataset.confirmDelMedia || "";
      const delFile = btn.dataset.delFile === "1";
      if (!mid) return;
      void (async () => {
        try {
          const res = (await callTool("app_delete_media", {
            media_id: mid,
            delete_file: delFile,
          })) as { structuredContent?: Snapshot };
          state.confirmDeleteMediaId = null;
          if (state.mediaBlobUrls[mid]) {
            URL.revokeObjectURL(state.mediaBlobUrls[mid]);
            const nextUrls = { ...state.mediaBlobUrls };
            delete nextUrls[mid];
            state.mediaBlobUrls = nextUrls;
          }
          if (res.structuredContent) applySnapshot(res.structuredContent, false);
        } catch (err) {
          showToast(err instanceof Error ? err.message : String(err), "error");
        }
      })();
    });
  });

  // Usage bindings
  root.querySelectorAll<HTMLButtonElement>("[data-usage-filter]").forEach((btn) => {
    btn.addEventListener("click", () => {
      state.usageSourceFilter = (btn.dataset.usageFilter as
        | "all"
        | "playground"
        | "media_studio"
        | "agent") || "all";
      render();
    });
  });

  document.getElementById("btn-ask-clear-usage")?.addEventListener("click", () => {
    state.confirmClearUsage = true;
    render();
  });

  document.getElementById("btn-cancel-clear-usage")?.addEventListener("click", () => {
    state.confirmClearUsage = false;
    render();
  });

  document.getElementById("btn-confirm-clear-usage")?.addEventListener("click", () => {
    void (async () => {
      try {
        const res = (await callTool("app_clear_usage", {})) as {
          structuredContent?: Snapshot;
        };
        state.confirmClearUsage = false;
        if (res.structuredContent) applySnapshot(res.structuredContent, false);
      } catch (err) {
        showToast(err instanceof Error ? err.message : String(err), "error");
      }
    })();
  });
}

function render(): void {
  const root = document.getElementById("app");
  if (!root) return;

  const snap = state.snapshot;
  const toastHtml = state.toastMessage
    ? `<div class="toast toast-${state.toastType}">
         <span>${escapeHtml(state.toastMessage)}</span>
         <button type="button" class="btn-mini" id="btn-dismiss-toast">×</button>
       </div>`
    : "";

  let bodyHtml = `<div class="scroll-pane"><div class="card muted">正在加载 Vertex Studio...</div></div>`;
  if (snap) {
    if (state.activeTab === "playground") {
      bodyHtml = renderPlaygroundView(snap);
    } else if (state.activeTab === "media") {
      bodyHtml = renderMediaView(snap);
    } else if (state.activeTab === "profiles") {
      bodyHtml = renderProfilesView(snap);
    } else {
      bodyHtml = renderUsageView(snap);
    }
  }

  root.innerHTML = `
    ${renderTopbar(snap)}
    ${toastHtml}
    <main class="main-area">${bodyHtml}</main>
  `;
  bindEvents(root);
}

// Register handlers BEFORE connecting so no host notification is missed.
app.ontoolinput = () => {
  render();
};

app.ontoolresult = (result) => {
  const sc = (result as { structuredContent?: Snapshot })?.structuredContent;
  if (sc && Array.isArray(sc.profiles)) {
    applySnapshot(sc);
  }
};

app.onhostcontextchanged = (ctx) => {
  if (ctx.theme) applyDocumentTheme(ctx.theme);
  if (ctx.styles?.variables) applyHostStyleVariables(ctx.styles.variables);
};

async function init(): Promise<void> {
  render();
  await app.connect();
  const ctx = app.getHostContext();
  if (ctx?.theme) applyDocumentTheme(ctx.theme);
  if (ctx?.styles?.variables) applyHostStyleVariables(ctx.styles.variables);

  const caps = app.getHostCapabilities();
  state.capabilities = {
    canMessage: Boolean(caps?.message),
    canUpdateContext: Boolean(caps?.updateModelContext),
    canOpenLinks: Boolean(caps?.openLinks),
    canServerTools: Boolean(caps?.serverTools),
  };

  if (!state.snapshot && state.capabilities.canServerTools) {
    try {
      const res = (await callTool("app_get_snapshot", {})) as {
        structuredContent?: Snapshot;
      };
      if (res.structuredContent) {
        applySnapshot(res.structuredContent);
        return;
      }
    } catch {
      // Wait for ontoolresult if initial snapshot call is not yet ready
    }
  }
  render();
}

void init();
