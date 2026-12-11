import { ICONS } from "../constants.js";
import {
  escapeHtml,
  formatLocalTime,
  formatTokens,
  formatUsd,
  pctTone,
  state,
} from "../store.js";
import type { Snapshot } from "../types.js";

export function renderUsageView(snap: Snapshot): string {
  const usage = snap.usage;
  const totals = usage.totals;
  const activeProfile = snap.active_profile;
  const activeBreakdown = activeProfile
    ? usage.by_profile.find((b) => b.profile_id === activeProfile.id)
    : null;

  const filteredRecords = (usage.recent_records || []).filter((r) => {
    if (state.usageSourceFilter === "all") return true;
    return r.source === state.usageSourceFilter;
  });

  const maxProfileSpend = Math.max(
    0.000001,
    ...usage.by_profile.map((b) => b.estimated_cost_usd)
  );
  const maxModelSpend = Math.max(
    0.000001,
    ...usage.by_model.map((m) => m.estimated_cost_usd)
  );

  const budgetSectionHtml =
    activeProfile && activeBreakdown && activeProfile.monthly_budget_usd > 0
      ? (() => {
          const pct = Math.min(100, activeBreakdown.budget_pct);
          const tone = pctTone(pct);
          return `
            <div style="margin-top:4px;">
              <div class="row-between" style="font-size:11.5px;margin-bottom:4px;">
                <span class="muted">当前配置预算参考（${escapeHtml(activeProfile.label)}）</span>
                <span class="mono">${formatUsd(activeBreakdown.estimated_cost_usd)} / ${formatUsd(
                  activeProfile.monthly_budget_usd
                )} (${activeBreakdown.budget_pct}%)</span>
              </div>
              <div class="progress-track">
                <div class="progress-fill ${tone}" style="width:${pct}%"></div>
              </div>
            </div>
          `;
        })()
      : `<div class="muted">当前配置未设置月度预算上限（可在「配置与连接」中按需设置参考预算）。</div>`;

  return `
    <div class="scroll-pane">
      <div class="container-narrow stack">
        <div class="row-between">
          <div>
            <strong style="font-size:14px;">本月用量与费用估算（${escapeHtml(usage.month)}）</strong>
            <div class="muted">按配置、模型与调用来源（Playground / Antigravity Agent）统计</div>
          </div>
          <div class="row-gap">
            ${
              state.confirmClearUsage
                ? `<button type="button" class="btn-mini btn-danger" id="btn-confirm-clear-usage">确认清空</button>
                   <button type="button" class="btn-mini" id="btn-cancel-clear-usage">取消</button>`
                : `<button type="button" class="btn-mini" id="btn-ask-clear-usage">${ICONS.trash} 清空记录</button>`
            }
          </div>
        </div>

        <div class="kpi-grid">
          <div class="kpi-hero">
            <div class="row-between">
              <span class="kpi-label">本月本地估算总支出</span>
              <span class="meta-pill">按标准付费层费率估算 · 含 Thinking Token</span>
            </div>
            <div class="kpi-val-lg">${formatUsd(totals.estimated_cost_usd)}</div>
            ${budgetSectionHtml}
          </div>

          <div class="kpi-card">
            <div class="kpi-label">本月总 Token</div>
            <div class="kpi-val">${formatTokens(totals.total_tokens)}</div>
          </div>
          <div class="kpi-card">
            <div class="kpi-label">调用次数（对话 / 媒体 / Agent）</div>
            <div class="kpi-val">${totals.calls} <span style="font-size:12px;color:var(--text-secondary);">(${totals.playground_calls}/${totals.media_calls || 0}/${totals.agent_calls})</span></div>
          </div>
          <div class="kpi-card">
            <div class="kpi-label">Thinking Token</div>
            <div class="kpi-val">${formatTokens(totals.thought_tokens)}</div>
          </div>
        </div>

        <div class="card">
          <strong style="font-size:12.5px;">按配置统计（Vertex AI / Google AI Studio）</strong>
          <div class="table-wrap" style="margin-top:6px;">
            <table>
              <thead>
                <tr>
                  <th>配置</th>
                  <th>模式</th>
                  <th>调用</th>
                  <th>Token</th>
                  <th>估算费用</th>
                  <th>预算占比</th>
                </tr>
              </thead>
              <tbody>
                ${
                  usage.by_profile.length > 0
                    ? usage.by_profile
                        .map((b) => {
                          const share = Math.round(
                            (b.estimated_cost_usd / maxProfileSpend) * 100
                          );
                          return `
                          <tr>
                            <td>${escapeHtml(b.profile_label)}</td>
                            <td><span class="badge ${
                              b.mode === "ai_studio" ? "badge-studio" : "badge-vertex"
                            }">${b.mode === "ai_studio" ? "AI Studio" : "Vertex AI"}</span></td>
                            <td class="mono">${b.calls}</td>
                            <td class="mono">${formatTokens(b.total_tokens)}</td>
                            <td class="mono">
                              <div class="mini-bar-wrap">
                                <span>${formatUsd(b.estimated_cost_usd)}</span>
                                <span class="mini-bar"><span class="mini-bar-fill" style="width:${share}%"></span></span>
                              </div>
                            </td>
                            <td class="mono">${
                              b.monthly_budget_usd > 0 ? `${b.budget_pct}%` : "-"
                            }</td>
                          </tr>
                        `;
                        })
                        .join("")
                    : `<tr><td colspan="6" class="muted">暂无调用记录</td></tr>`
                }
              </tbody>
            </table>
          </div>
        </div>

        <div class="card">
          <strong style="font-size:12.5px;">按模型统计</strong>
          <div class="table-wrap" style="margin-top:6px;">
            <table>
              <thead>
                <tr>
                  <th>模型</th>
                  <th>调用</th>
                  <th>输入</th>
                  <th>输出 + 思考</th>
                  <th>估算费用</th>
                </tr>
              </thead>
              <tbody>
                ${
                  usage.by_model.length > 0
                    ? usage.by_model
                        .map((m) => {
                          const share = Math.round(
                            (m.estimated_cost_usd / maxModelSpend) * 100
                          );
                          return `
                          <tr>
                            <td class="mono">${escapeHtml(m.model)}</td>
                            <td class="mono">${m.calls}</td>
                            <td class="mono">${formatTokens(m.input_tokens)}</td>
                            <td class="mono">${formatTokens(m.output_tokens + m.thought_tokens)}</td>
                            <td class="mono">
                              <div class="mini-bar-wrap">
                                <span>${formatUsd(m.estimated_cost_usd)}</span>
                                <span class="mini-bar"><span class="mini-bar-fill" style="width:${share}%"></span></span>
                              </div>
                            </td>
                          </tr>
                        `;
                        })
                        .join("")
                    : `<tr><td colspan="5" class="muted">暂无调用记录</td></tr>`
                }
              </tbody>
            </table>
          </div>
        </div>

        <div class="card">
          <div class="row-between">
            <strong style="font-size:12.5px;">最近调用记录</strong>
            <div class="filter-pills">
              <button type="button" class="filter-pill-btn ${
                state.usageSourceFilter === "all" ? "active" : ""
              }" data-usage-filter="all">全部</button>
              <button type="button" class="filter-pill-btn ${
                state.usageSourceFilter === "playground" ? "active" : ""
              }" data-usage-filter="playground">Playground</button>
              <button type="button" class="filter-pill-btn ${
                state.usageSourceFilter === "media_studio" ? "active" : ""
              }" data-usage-filter="media_studio">媒体创作</button>
              <button type="button" class="filter-pill-btn ${
                state.usageSourceFilter === "agent" ? "active" : ""
              }" data-usage-filter="agent">Agent</button>
            </div>
          </div>
          <div class="table-wrap" style="margin-top:6px;">
            <table>
              <thead>
                <tr>
                  <th>时间</th>
                  <th>来源</th>
                  <th>模型</th>
                  <th>Token</th>
                  <th>费用</th>
                  <th>提示词摘要</th>
                </tr>
              </thead>
              <tbody>
                ${
                  filteredRecords.length > 0
                    ? filteredRecords
                        .slice(0, 30)
                        .map(
                          (r) => `
                          <tr>
                            <td class="mono">${escapeHtml(formatLocalTime(r.timestamp))}</td>
                            <td>${
                              r.source === "agent"
                                ? "Agent"
                                : r.source === "media_studio"
                                ? "媒体创作"
                                : "Playground"
                            }</td>
                            <td class="mono">${escapeHtml(r.model)}</td>
                            <td class="mono">${formatTokens(r.total_tokens)}</td>
                            <td class="mono">${formatUsd(r.estimated_cost_usd)}</td>
                            <td class="muted">${escapeHtml(r.prompt_preview)}</td>
                          </tr>
                        `
                        )
                        .join("")
                    : `<tr><td colspan="6" class="muted">暂无记录</td></tr>`
                }
              </tbody>
            </table>
          </div>
        </div>
      </div>
    </div>
  `;
}
