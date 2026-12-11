import { ICONS, MEDIA_STARTER_PROMPTS } from "../constants.js";
import {
  escapeHtml,
  formatBytes,
  formatLocalTime,
  formatUsd,
  state,
} from "../store.js";
import type { MediaItem, Snapshot } from "../types.js";

function findMediaById(snap: Snapshot, id: string): MediaItem | undefined {
  return (snap.media_items || []).find((m) => m.id === id);
}

function renderIngredientsStrip(snap: Snapshot): string {
  const sub = state.mediaSubTab;
  const vd = state.mediaVideoDraft;
  const chips: string[] = [];

  if (sub === "video") {
    if (vd.first_frame_media_id) {
      const f1 = findMediaById(snap, vd.first_frame_media_id);
      chips.push(
        `<span class="ing-chip">${ICONS.image} 首帧: ${escapeHtml(
          f1?.filename || vd.first_frame_media_id
        )} <button type="button" class="btn-mini" data-clear-slot="first_frame">×</button></span>`
      );
    }
    if (vd.last_frame_media_id) {
      const f2 = findMediaById(snap, vd.last_frame_media_id);
      chips.push(
        `<span class="ing-chip">${ICONS.image} 尾帧: ${escapeHtml(
          f2?.filename || vd.last_frame_media_id
        )} <button type="button" class="btn-mini" data-clear-slot="last_frame">×</button></span>`
      );
    }
    if (vd.extend_media_id) {
      const ext = findMediaById(snap, vd.extend_media_id);
      chips.push(
        `<span class="ing-chip is-studio">${ICONS.film} 续写源: ${escapeHtml(
          ext?.filename || vd.extend_media_id
        )} <button type="button" class="btn-mini" data-clear-slot="extend">×</button></span>`
      );
    }
  }

  for (const rid of state.mediaRefIds) {
    const item = findMediaById(snap, rid);
    chips.push(
      `<span class="ing-chip">${ICONS.image} 参考图: ${escapeHtml(
        item?.filename || rid
      )} <button type="button" class="btn-mini" data-remove-ref-id="${escapeHtml(rid)}">×</button></span>`
    );
  }

  state.mediaInlineFiles.forEach((f, idx) => {
    chips.push(
      `<span class="ing-chip is-studio">${ICONS.paperclip} 本地参考: ${escapeHtml(
        f.name
      )} (${formatBytes(f.size_bytes)}) <button type="button" class="btn-mini" data-remove-inline-media="${idx}">×</button></span>`
    );
  });

  if (chips.length === 0) {
    const hint =
      sub === "video"
        ? "可直接从下方画廊选图设为「首帧 / 尾帧 / 参考图」，或上传本地参考图。"
        : sub === "music"
        ? "支持最多 10 张图像激发灵感配乐（点击下方图片卡「看图配乐」或上传本地图）。"
        : "可选添加最多 6 张参考图进行风格融合或角色一致性编辑。";
    return `<div class="ingredients-bar"><span class="muted">${ICONS.wand} ${hint}</span></div>`;
  }

  return `
    <div class="ingredients-bar">
      <span style="font-size:11px;font-weight:650;color:var(--text-secondary);">素材槽位:</span>
      ${chips.join("")}
    </div>
  `;
}

function renderMediaControls(snap: Snapshot): string {
  const sub = state.mediaSubTab;
  const activeMode = snap.active_profile?.mode || "vertex_ai";
  const mediaCatalog = snap.catalog.media;

  if (sub === "image") {
    const d = state.mediaImageDraft;
    const models = mediaCatalog.image || [];
    const curModel = models.find((m) => m.id === d.model) || models[0];
    const ratios = curModel?.aspect_ratios || ["16:9", "9:16", "1:1", "4:3", "3:4"];
    const sizes = curModel?.sizes || ["1K", "2K", "4K"];
    const estCost = curModel?.est_usd_by_size?.[d.image_size] ?? 0.067;

    return `
      <div class="grid-2">
        <div class="field">
          <label>生图模型 (Nano Banana)</label>
          <select class="select" id="media-img-model">
            ${models
              .map(
                (m) =>
                  `<option value="${escapeHtml(m.id)}" ${
                    d.model === m.id ? "selected" : ""
                  }>${escapeHtml(m.label)} (${escapeHtml(m.id)})</option>`
              )
              .join("")}
          </select>
        </div>
        <div class="grid-2">
          <div class="field">
            <label>画面比例</label>
            <select class="select" id="media-img-ratio">
              ${ratios
                .map(
                  (r) =>
                    `<option value="${r}" ${d.aspect_ratio === r ? "selected" : ""}>${r}</option>`
                )
                .join("")}
            </select>
          </div>
          <div class="field">
            <label>分辨率 (预估 ${formatUsd(estCost)}/张)</label>
            <select class="select" id="media-img-size">
              ${sizes
                .map(
                  (s) =>
                    `<option value="${s}" ${d.image_size === s ? "selected" : ""}>${s}</option>`
                )
                .join("")}
            </select>
          </div>
        </div>
      </div>
    `;
  }

  if (sub === "video") {
    const d = state.mediaVideoDraft;
    const models = mediaCatalog.video || [];
    const curModel = models.find((m) => m.id === d.model) || models[0];
    const isOmni = d.model.includes("omni");
    const minDur = curModel?.min_duration || 4;
    const maxDur =
      isOmni &&
      ((d.first_frame_media_id && d.last_frame_media_id) || d.extend_media_id)
        ? 10
        : curModel?.max_duration || 8;
    const durations: number[] = [];
    for (let s = minDur; s <= maxDur; s += 1) durations.push(s);

    const compatible = curModel?.backends.includes(activeMode);
    const compatNotice = !compatible
      ? `<div class="toast toast-info" style="margin:0;">
           <span>提示：当前激活配置为 <strong>${
             activeMode === "ai_studio" ? "Google AI Studio" : "Vertex AI"
           }</strong>，建议选用 ${
             activeMode === "ai_studio"
               ? "<code>gemini-omni-1.2-flash</code>"
               : "<code>veo-3.1-generate-001</code>"
           }（或去顶部下拉框切换配置）。</span>
         </div>`
      : "";

    return `
      ${compatNotice}
      <div class="grid-2">
        <div class="field">
          <label>视频模型 (${activeMode === "ai_studio" ? "AI Studio 推荐 Omni" : "Vertex AI 推荐 Veo"})</label>
          <select class="select" id="media-vid-model">
            ${models
              .map((m) => {
                const tag = m.backends.includes("ai_studio") ? "[AI Studio]" : "[Vertex AI]";
                return `<option value="${escapeHtml(m.id)}" ${
                  d.model === m.id ? "selected" : ""
                }>${tag} ${escapeHtml(m.label)}</option>`;
              })
              .join("")}
          </select>
        </div>
        <div class="grid-2">
          <div class="field">
            <label>比例</label>
            <select class="select" id="media-vid-ratio">
              ${(curModel?.aspect_ratios || ["16:9", "9:16"])
                .map(
                  (r) =>
                    `<option value="${r}" ${d.aspect_ratio === r ? "selected" : ""}>${r}</option>`
                )
                .join("")}
            </select>
          </div>
          <div class="field">
            <label>清晰度</label>
            <select class="select" id="media-vid-res">
              ${(curModel?.resolutions || ["720p", "1080p"])
                .map(
                  (res) =>
                    `<option value="${res}" ${d.resolution === res ? "selected" : ""}>${res}</option>`
                )
                .join("")}
            </select>
          </div>
        </div>
      </div>
      <div class="grid-2">
        <div class="field">
          <label>时长 (秒)</label>
          <select class="select" id="media-vid-dur">
            ${durations
              .map(
                (sec) =>
                  `<option value="${sec}" ${d.duration_sec === sec ? "selected" : ""}>${sec} 秒</option>`
              )
              .join("")}
          </select>
        </div>
        <div class="field" style="justify-content:flex-end;">
          ${
            curModel?.supports_audio_toggle
              ? `<label class="switch-row" style="padding:5px 0;">
                   <span>生成原生同步音频</span>
                   <span class="switch">
                     <input type="checkbox" id="media-vid-audio" ${d.generate_audio ? "checked" : ""} />
                     <span class="switch-slider"></span>
                   </span>
                 </label>`
              : `<span class="muted" style="padding:6px 0;">Omni 1.2 Flash 原生自带场景音效与对白</span>`
          }
        </div>
      </div>
    `;
  }

  // Music sub-tab
  const dm = state.mediaMusicDraft;
  const musicModels = mediaCatalog.music || [];
  const curMusic = musicModels.find((m) => m.id === dm.model) || musicModels[0];
  return `
    <div class="grid-2">
      <div class="field">
        <label>配乐模型 (Flow Music 同款 Lyria)</label>
        <select class="select" id="media-mus-model">
          ${musicModels
            .map(
              (m) =>
                `<option value="${escapeHtml(m.id)}" ${
                  dm.model === m.id ? "selected" : ""
                }>${escapeHtml(m.label)} (${escapeHtml(m.id)})</option>`
            )
            .join("")}
        </select>
      </div>
      <div class="field" style="justify-content:center;">
        <span class="muted">${escapeHtml(curMusic?.description || "")} · 约 ${formatUsd(
    curMusic?.est_usd_per_request ?? 0.08
  )} / 首</span>
      </div>
    </div>
  `;
}

function renderMediaGalleryCard(item: MediaItem): string {
  const blobUrl = state.mediaBlobUrls[item.id];
  const isLoading = Boolean(state.loadingMediaIds[item.id]);
  const confirming = state.confirmDeleteMediaId === item.id;
  const pathEncoded = btoa(unescape(encodeURIComponent(item.file_path || "")));
  const copied = state.copiedKey === `mpath-${item.id}`;

  let previewHtml = "";
  if (item.kind === "image") {
    previewHtml = blobUrl
      ? `<div class="media-preview-box"><img class="media-preview-img" src="${blobUrl}" alt="${escapeHtml(
          item.filename
        )}" /></div>`
      : `<div class="media-preview-box">
           <div class="media-placeholder">
             ${ICONS.image}
             <span>${isLoading ? "正在读取图像..." : "图像已保存到本地"}</span>
             ${
               !isLoading && item.file_exists !== false
                 ? `<button type="button" class="btn-mini" data-load-media="${escapeHtml(
                     item.id
                   )}">加载预览</button>`
                 : ""
             }
           </div>
         </div>`;
  } else if (item.kind === "video") {
    previewHtml = blobUrl
      ? `<div class="media-preview-box"><video class="media-preview-video" controls playsinline src="${blobUrl}"></video></div>`
      : `<div class="media-preview-box">
           <div class="media-placeholder">
             ${ICONS.film}
             <span>${isLoading ? "正在分块加载视频..." : `${item.resolution || "MP4"} · ${formatBytes(item.size_bytes)}`}</span>
             ${
               !isLoading && item.file_exists !== false
                 ? `<button type="button" class="btn-mini btn-primary" data-load-media="${escapeHtml(
                     item.id
                   )}">${ICONS.play} 加载播放预览</button>`
                 : `<span class="muted">本地文件已移动或删除</span>`
             }
           </div>
         </div>`;
  } else {
    previewHtml = blobUrl
      ? `<div class="media-audio-wrap">
           <div class="row-between">
             <span class="badge badge-studio">${ICONS.music} ${escapeHtml(item.model)}</span>
             <span class="muted mono">${formatBytes(item.size_bytes)}</span>
           </div>
           <audio class="media-preview-audio" controls src="${blobUrl}"></audio>
         </div>`
      : `<div class="media-audio-wrap">
           <div class="row-between">
             <span class="badge badge-studio">${ICONS.music} ${escapeHtml(item.model)}</span>
             ${
               !isLoading && item.file_exists !== false
                 ? `<button type="button" class="btn-mini" data-load-media="${escapeHtml(
                     item.id
                   )}">${ICONS.play} 加载试听</button>`
                 : `<span class="muted">${isLoading ? "加载中..." : "文件不存在"}</span>`
             }
           </div>
         </div>`;
  }

  const flowActions: string[] = [];
  if (item.kind === "image" && item.file_exists !== false) {
    flowActions.push(
      `<button type="button" class="btn-mini" data-set-first-frame="${escapeHtml(item.id)}">设为首帧</button>`,
      `<button type="button" class="btn-mini" data-set-last-frame="${escapeHtml(item.id)}">设为尾帧</button>`,
      `<button type="button" class="btn-mini" data-add-ref-media="${escapeHtml(item.id)}">+ 参考图</button>`,
      `<button type="button" class="btn-mini" data-music-from-image="${escapeHtml(item.id)}">${ICONS.music} 看图配乐</button>`
    );
  }
  if (item.kind === "video" && item.file_exists !== false) {
    flowActions.push(
      `<button type="button" class="btn-mini" data-extend-video="${escapeHtml(item.id)}">${ICONS.film} 续写镜头</button>`
    );
  }

  const lyricsHtml =
    item.kind === "music" && item.lyrics
      ? `<details class="thought-box" style="margin:2px 0 0;">
           <summary>歌词 / 编曲结构</summary>
           <div class="thought-content">${escapeHtml(item.lyrics)}</div>
         </details>`
      : "";

  const metaBits = [
    item.model,
    item.aspect_ratio || "",
    item.resolution || "",
    item.duration_sec ? `${item.duration_sec}s` : "",
    item.cost_usd > 0 ? formatUsd(item.cost_usd) : "",
    formatLocalTime(item.created_at),
  ].filter(Boolean);

  return `
    <article class="media-card">
      ${previewHtml}
      <div class="media-card-body">
        <div class="row-between">
          <span class="badge ${
            item.mode === "ai_studio" ? "badge-studio" : "badge-vertex"
          }">${item.mode === "ai_studio" ? "AI Studio" : "Vertex AI"}</span>
          <span class="muted mono" style="font-size:10.5px;">${escapeHtml(
            metaBits.slice(1).join(" · ")
          )}</span>
        </div>
        <div class="media-prompt-txt" title="${escapeHtml(item.prompt)}">${escapeHtml(
    item.prompt
  )}</div>
        ${lyricsHtml}
        <div class="media-card-actions">
          ${flowActions.join("")}
          <button type="button" class="btn-mini" data-copy-b64="${pathEncoded}" data-copy-key="mpath-${escapeHtml(
    item.id
  )}">${copied ? `${ICONS.check} 已复制路径` : `${ICONS.copy} 路径`}</button>
          ${
            confirming
              ? `<button type="button" class="btn-mini btn-danger" data-confirm-del-media="${escapeHtml(
                  item.id
                )}" data-del-file="1">删文件</button>
                 <button type="button" class="btn-mini" data-confirm-del-media="${escapeHtml(
                   item.id
                 )}" data-del-file="0">仅移除记录</button>
                 <button type="button" class="btn-mini" data-cancel-del-media>取消</button>`
              : `<button type="button" class="btn-mini" data-ask-del-media="${escapeHtml(
                  item.id
                )}">${ICONS.trash}</button>`
          }
        </div>
      </div>
    </article>
  `;
}

export function renderMediaView(snap: Snapshot): string {
  if (!snap.profiles || snap.profiles.length === 0) {
    return `
      <div class="scroll-pane">
        <div class="card container-narrow stack" style="text-align:center;padding:24px;">
          <div style="font-weight:700;font-size:15px;">先添加一个 Vertex AI 或 Google AI Studio 配置</div>
          <p class="muted" style="margin:0;">即可在媒体创作室调用 Nano Banana 生图、Omni 1.2 / Veo 3.1 视频生成与 Lyria 3.5 AI 配乐。</p>
          <div class="row-gap" style="justify-content:center;">
            <button type="button" class="btn btn-primary" data-quick-setup="vertex_ai">${ICONS.plus} 配置 Vertex AI</button>
            <button type="button" class="btn btn-studio" data-quick-setup="ai_studio">${ICONS.plus} 配置 AI Studio Key</button>
          </div>
        </div>
      </div>
    `;
  }

  const sub = state.mediaSubTab;
  const activeJob = state.activeMediaJob;
  const isRunning = Boolean(activeJob && !activeJob.finished);
  const promptVal =
    sub === "image"
      ? state.mediaImageDraft.prompt
      : sub === "video"
      ? state.mediaVideoDraft.prompt
      : state.mediaMusicDraft.prompt;

  const dirCopied = state.copiedKey === "media-dir";
  const dirBarHtml = state.mediaDirEditing
    ? `<div class="media-dir-bar">
         <div class="row-gap" style="flex:1;min-width:220px;">
           ${ICONS.folder}
           <input class="input mono" id="media-dir-input" type="text" value="${escapeHtml(
             state.mediaDirDraft || snap.media_output_dir
           )}" style="flex:1;" />
         </div>
         <div class="row-gap">
           <button type="button" class="btn-mini btn-primary" id="btn-save-media-dir">保存目录</button>
           <button type="button" class="btn-mini" id="btn-cancel-media-dir">取消</button>
         </div>
       </div>`
    : `<div class="media-dir-bar">
         <div class="row-gap" style="min-width:0;">
           ${ICONS.folder}
           <span class="muted">自动保存目录：</span>
           <code class="inline-code">${escapeHtml(snap.media_output_dir)}</code>
         </div>
         <div class="row-gap">
           <button type="button" class="btn-mini" data-copy-text="${escapeHtml(
             snap.media_output_dir
           )}" data-copy-key="media-dir">${
        dirCopied ? `${ICONS.check} 已复制` : `${ICONS.copy} 复制`
      }</button>
           <button type="button" class="btn-mini" id="btn-edit-media-dir">${ICONS.edit} 更改</button>
           <button type="button" class="btn-mini" data-open-link="https://labs.google/flow">${ICONS.external} Google Flow 网页版</button>
         </div>
       </div>`;

  const progressBanner =
    isRunning && activeJob
      ? `<div class="card row-between" style="border-color:var(--vertex);">
           <div class="row-gap">
             <span class="pulse-dot"></span>
             <div>
               <div style="font-weight:650;">${escapeHtml(activeJob.stage)} · ${escapeHtml(
          activeJob.model
        )}</div>
               <div class="muted">已耗时 ${Math.round(activeJob.latency_ms / 1000)}s（视频与音乐生成通常需数十秒至数分钟）</div>
             </div>
           </div>
           <button type="button" class="btn btn-danger" id="btn-media-stop">${ICONS.stop} 取消</button>
         </div>`
      : "";

  const starters = MEDIA_STARTER_PROMPTS[sub] || [];
  const items = snap.media_items || [];

  return `
    <div class="scroll-pane">
      <div class="container-narrow stack">
        ${dirBarHtml}

        <div class="media-subtabs">
          <button type="button" class="tab-btn ${sub === "image" ? "active" : ""}" data-media-subtab="image">${ICONS.image} 分镜生图 (Nano Banana)</button>
          <button type="button" class="tab-btn ${sub === "video" ? "active" : ""}" data-media-subtab="video">${ICONS.film} 视频生成 (Omni / Veo)</button>
          <button type="button" class="tab-btn ${sub === "music" ? "active" : ""}" data-media-subtab="music">${ICONS.music} AI 配乐 (Lyria 3.5)</button>
        </div>

        <div class="card stack">
          ${renderMediaControls(snap)}
          ${renderIngredientsStrip(snap)}

          <div class="field">
            <div class="row-between">
              <label>创作提示词</label>
              <div class="row-gap">
                ${starters
                  .map((st) => {
                    const enc = btoa(unescape(encodeURIComponent(st.prompt)));
                    return `<button type="button" class="btn-mini btn-pill" data-media-starter="${enc}">${ICONS.sparkles} ${escapeHtml(
                      st.label
                    )}</button>`;
                  })
                  .join("")}
              </div>
            </div>
            <textarea
              class="textarea"
              id="media-prompt-input"
              style="min-height:76px;"
              placeholder="${
                sub === "image"
                  ? "描述画面主体、构图、光线、镜头质感..."
                  : sub === "video"
                  ? "描述镜头运动、场景变化、光影与环境声音..."
                  : "描述曲风、乐器编排、情绪、BPM 或使用 [0:00 - 0:20] 分段歌词..."
              }"
              ${isRunning ? "disabled" : ""}
            >${escapeHtml(promptVal)}</textarea>
          </div>

          <div class="row-between">
            <div class="row-gap">
              <input type="file" id="media-ref-picker" accept="image/*" multiple style="display:none;" />
              <button type="button" class="btn-mini btn-pill" id="btn-attach-media-ref" ${
                isRunning ? "disabled" : ""
              }>${ICONS.paperclip} 上传参考图片</button>
            </div>
            <button type="button" class="btn ${
              sub === "music" ? "btn-studio" : "btn-primary"
            }" id="btn-media-generate" ${isRunning ? "disabled" : ""}>
              ${ICONS.wand} ${
    isRunning
      ? "生成中..."
      : sub === "image"
      ? "生成图像"
      : sub === "video"
      ? "生成视频"
      : "生成音乐"
  }
            </button>
          </div>
        </div>

        ${progressBanner}

        <div class="row-between">
          <strong style="font-size:13.5px;">本地创作画廊 (${items.length})</strong>
          <span class="muted">图片可一键「设为首帧 / 尾帧 / 看图配乐」，视频支持「续写镜头」</span>
        </div>

        ${
          items.length > 0
            ? `<div class="media-grid">${items
                .map((it) => renderMediaGalleryCard(it))
                .join("")}</div>`
            : `<div class="card muted" style="text-align:center;padding:22px;">还没有媒体作品，输入提示词开始你的第一个分镜或配乐创作吧。</div>`
        }
      </div>
    </div>
  `;
}
