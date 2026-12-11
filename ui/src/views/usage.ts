import { escapeHtml, formatLocalTime, formatTokens, formatUsd, state } from "../store.js";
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

  const budgetBarHtml =
    activeProfile && activeBreakdown && activeProfile.monthly_budget_usd > 0
      ? (() => {
          const pct = Math.min(100, activeBreakdown.budget_pct);
          const cls = pct >= 95 ? "danger" : pct >= 75 ? "warn" : "";
          return `
            <div class="card">
              <div class="row-between">
                <span>当前配置月度参考进度：<strong>${escapeHtml(activeProfile.label)}</strong></span>
                <span class="mono">${formatUsd(activeBreakdown.estimated_cost_usd)} / ${formatUsd(
                  activeProfile.monthly_budget_usd
                )} (${activeBreakdown.budget_pct}%)</span>
              </div>
              <div class="progress-track">
                <div class="progress-fill ${cls}" style="width:${pct}%"></div>
              </div>
              <div class="muted" style="margin-top:5px;">
                费用为基于标准付费层公开费率的本地估算（含 Thinking Token），实际抵扣与账单以 Google Cloud Billing Reports 为准。
              </div>
            </div>
          `;
        })()
      : "";

  return `
    <div class="scroll-pane">
      <div class="stack">
        <div class="row-between">
          <div>
            <strong style="font-size:14px;">本月用量与费用估算（${escapeHtml(usage.month)}）</strong>
            <div class="muted">区分统计 Vertex AI 与 Google AI Studio（\$40 月度赠金）及 Agent / Playground 消耗</div>
          </div>
          <div class="row-gap">
            ${
              state.confirmClearUsage
                ? `<button type="button" class="btn-mini btn-danger" id="btn-confirm-clear-usage">确认清空</button>
                   <button type="button" class="btn-mini" id="btn-cancel-clear-usage">取消</button>`
                : `<button type="button" class="btn-mini" id="btn-ask-clear-usage">清空记录</button>`
            }
          </div>
        </div>

        <div class="kpi-grid">
          <div class="kpi-card">
            <div class="kpi-label">本月估算支出</div>
            <div class="kpi-val">${formatUsd(totals.estimated_cost_usd)}</div>
          </div>
          <div class="kpi-card">
            <div class="kpi-label">本月总 Token</div>
            <div class="kpi-val">${formatTokens(totals.total_tokens)}</div>
          </div>
          <div class="kpi-card">
            <div class="kpi-label">调用次数（面板 / Agent）</div>
            <div class="kpi-val">${totals.calls} <span style="font-size:12px;color:var(--text-secondary);">(${totals.playground_calls}/${totals.agent_calls})</span></div>
          </div>
          <div class="kpi-card">
            <div class="kpi-label">Thinking Token</div>
            <div class="kpi-val">${formatTokens(totals.thought_tokens)}</div>
          </div>
        </div>

        ${budgetBarHtml}

        <div class="card">
          <strong style="font-size:12.5px;">按配置统计（区分 GCP Vertex AI 与 AI Studio）</strong>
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
                        .map(
                          (b) => `
                          <tr>
                            <td>${escapeHtml(b.profile_label)}</td>
                            <td><span class="badge ${
                              b.mode === "ai_studio" ? "badge-studio" : "badge-vertex"
                            }">${b.mode === "ai_studio" ? "AI Studio" : "Vertex AI"}</span></td>
                            <td class="mono">${b.calls}</td>
                            <td class="mono">${formatTokens(b.total_tokens)}</td>
                            <td class="mono">${formatUsd(b.estimated_cost_usd)}</td>
                            <td class="mono">${
                              b.monthly_budget_usd > 0 ? `${b.budget_pct}%` : "-"
                            }</td>
                          </tr>
                        `
                        )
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
                        .map(
                          (m) => `
                          <tr>
                            <td class="mono">${escapeHtml(m.model)}</td>
                            <td class="mono">${m.calls}</td>
                            <td class="mono">${formatTokens(m.input_tokens)}</td>
                            <td class="mono">${formatTokens(m.output_tokens + m.thought_tokens)}</td>
                            <td class="mono">${formatUsd(m.estimated_cost_usd)}</td>
                          </tr>
                        `
                        )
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
            <select class="select" id="usage-source-filter" style="width:auto;">
              <option value="all" ${state.usageSourceFilter === "all" ? "selected" : ""}>全部来源</option>
              <option value="playground" ${state.usageSourceFilter === "playground" ? "selected" : ""}>Playground 面板</option>
              <option value="agent" ${state.usageSourceFilter === "agent" ? "selected" : ""}>Antigravity Agent 工具</option>
            </select>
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
                            <td>${r.source === "agent" ? "Agent" : "面板"}</td>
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
