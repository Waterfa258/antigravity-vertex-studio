export const STARTER_PROMPTS: Array<{ label: string; prompt: string }> = [
  {
    label: "代码审查与优化",
    prompt: "请对下面这段代码进行深度审查，指出潜在边界条件 Bug、性能瓶颈与更简洁的重构建议：\n\n",
  },
  {
    label: "结构化 JSON 抽取",
    prompt: "请从以下文本中提取关键实体、时间与结论，按清晰的 JSON 结构整理输出：\n\n",
  },
  {
    label: "深度推理与方案对比",
    prompt: "请对比以下两种技术方案的架构复杂度、成本与可维护性，并给出推荐决策：\n\n",
  },
];

export const BUDGET_PRESETS: Array<{ label: string; value: string }> = [
  { label: "不设上限", value: "" },
  { label: "$10", value: "10" },
  { label: "$40", value: "40" },
  { label: "$100", value: "100" },
  { label: "$300", value: "300" },
];

export const ICONS = {
  logo: `<svg class="brand-logo" viewBox="0 0 128 128" fill="none" aria-hidden="true">
    <rect x="12" y="12" width="104" height="104" rx="26" fill="#1A73E8" fill-opacity="0.14" stroke="#1A73E8" stroke-width="6"/>
    <path d="M64 32L90 47V77L64 92L38 77V47L64 32Z" stroke="#4285F4" stroke-width="6" stroke-linejoin="round"/>
    <path d="M51 54L64 78L77 54" stroke="#1A73E8" stroke-width="7" stroke-linecap="round" stroke-linejoin="round"/>
    <path d="M64 40L66.8 47.2L74 50L66.8 52.8L64 60L61.2 52.8L54 50L61.2 47.2L64 40Z" fill="#7C3AED"/>
  </svg>`,
  logoLg: `<svg class="hero-logo" viewBox="0 0 128 128" fill="none" aria-hidden="true">
    <rect x="12" y="12" width="104" height="104" rx="26" fill="#1A73E8" fill-opacity="0.14" stroke="#1A73E8" stroke-width="5.5"/>
    <path d="M64 32L90 47V77L64 92L38 77V47L64 32Z" stroke="#4285F4" stroke-width="5.5" stroke-linejoin="round"/>
    <path d="M51 54L64 78L77 54" stroke="#1A73E8" stroke-width="6.5" stroke-linecap="round" stroke-linejoin="round"/>
    <path d="M64 40L66.8 47.2L74 50L66.8 52.8L64 60L61.2 52.8L54 50L61.2 47.2L64 40Z" fill="#7C3AED"/>
  </svg>`,
  sparkles: `<svg class="ico" viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"><path d="M8 2.2 9.3 5.7 12.8 7 9.3 8.3 8 11.8 6.7 8.3 3.2 7 6.7 5.7 8 2.2Z"/><path d="M12.7 11.2 13.2 12.5 14.5 13 13.2 13.5 12.7 14.8 12.2 13.5 10.9 13 12.2 12.5 12.7 11.2Z"/></svg>`,
  sliders: `<svg class="ico" viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round"><path d="M2.5 4h11M2.5 8h11M2.5 12h11"/><circle cx="5.5" cy="4" r="1.4" fill="var(--bg-primary)"/><circle cx="10.5" cy="8" r="1.4" fill="var(--bg-primary)"/><circle cx="6.5" cy="12" r="1.4" fill="var(--bg-primary)"/></svg>`,
  cloud: `<svg class="ico" viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"><path d="M4.5 12.5h7.3a2.7 2.7 0 0 0 .4-5.37A4.2 4.2 0 0 0 4.1 6.2a3.1 3.1 0 0 0 .4 6.3Z"/></svg>`,
  key: `<svg class="ico" viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"><circle cx="5.6" cy="10.4" r="2.9"/><path d="m7.7 8.3 5.5-5.5M11.3 4.7l1.8 1.8M12.9 3.1l1.5 1.5"/></svg>`,
  chart: `<svg class="ico" viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"><path d="M2.5 13.5h11"/><rect x="3.5" y="8" width="2.2" height="4" rx="0.5"/><rect x="7" y="5.2" width="2.2" height="6.8" rx="0.5"/><rect x="10.5" y="3" width="2.2" height="9" rx="0.5"/></svg>`,
  send: `<svg class="ico-sm" viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"><path d="M13.8 2.2 7.2 8.8"/><path d="m13.8 2.2-4.2 11.6-2.4-5-5-2.4 11.6-4.2Z"/></svg>`,
  stop: `<svg class="ico-sm" viewBox="0 0 16 16" fill="currentColor"><rect x="3.5" y="3.5" width="9" height="9" rx="1.8"/></svg>`,
  paperclip: `<svg class="ico-sm" viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"><path d="m12.8 7.3-5.3 5.3a3.2 3.2 0 0 1-4.5-4.5l5.8-5.8a2.1 2.1 0 0 1 3 3l-5.7 5.7a1 1 0 0 1-1.4-1.4l5-5"/></svg>`,
  copy: `<svg class="ico-sm" viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"><rect x="5.5" y="5.5" width="8" height="8" rx="1.5"/><path d="M10.5 5.5V3.7A1.2 1.2 0 0 0 9.3 2.5H3.7A1.2 1.2 0 0 0 2.5 3.7v5.6a1.2 1.2 0 0 0 1.2 1.2h1.8"/></svg>`,
  check: `<svg class="ico-sm" viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="m3.5 8.5 3 3 6-6.5"/></svg>`,
  external: `<svg class="ico-sm" viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"><path d="M6.5 3.5H3.8A1.3 1.3 0 0 0 2.5 4.8v7.4a1.3 1.3 0 0 0 1.3 1.3h7.4a1.3 1.3 0 0 0 1.3-1.3V9.5"/><path d="M9.5 2.5h4v4"/><path d="M13.5 2.5 7.5 8.5"/></svg>`,
  plus: `<svg class="ico-sm" viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round"><path d="M8 3.2v9.6M3.2 8h9.6"/></svg>`,
  trash: `<svg class="ico-sm" viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"><path d="M3 4.5h10M6 4.5V3.1c0-.33.27-.6.6-.6h2.8c.33 0 .6.27.6.6v1.4M4.8 4.5l.6 8.3c.03.4.36.7.76.7h3.68c.4 0 .73-.3.76-.7l.6-8.3"/></svg>`,
  edit: `<svg class="ico-sm" viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"><path d="M11.2 2.7a1.5 1.5 0 0 1 2.1 2.1L5.6 12.5l-3 .7.7-3 7.9-7.5Z"/></svg>`,
  bolt: `<svg class="ico-sm" viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"><path d="M9.2 1.8 3.6 9h4.1l-.9 5.2L12.4 7H8.3l.9-5.2Z"/></svg>`,
  brain: `<svg class="ico-sm" viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.4" stroke-linecap="round" stroke-linejoin="round"><path d="M6 2.8a2.3 2.3 0 0 0-2.3 2.3c0 .3.06.6.17.86A2.3 2.3 0 0 0 2.5 8c0 .84.45 1.58 1.13 1.98a2.2 2.2 0 0 0 2.17 2.92H7.5V3.5A2.2 2.2 0 0 0 6 2.8Z"/><path d="M10 2.8a2.3 2.3 0 0 1 2.3 2.3c0 .3-.06.6-.17.86A2.3 2.3 0 0 1 13.5 8c0 .84-.45 1.58-1.13 1.98a2.2 2.2 0 0 1-2.17 2.92H8.5V3.5A2.2 2.2 0 0 1 10 2.8Z"/></svg>`,
  shield: `<svg class="ico-sm" viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"><path d="M8 2.2 3.2 4.1v3.7c0 3 2 5.3 4.8 6.1 2.8-.8 4.8-3.1 4.8-6.1V4.1L8 2.2Z"/><path d="m5.8 8.2 1.5 1.5 3-3.2"/></svg>`,
  link: `<svg class="ico-sm" viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"><path d="M6.8 9.2 9.2 6.8"/><path d="M5.5 7.4 4.1 8.8a2.3 2.3 0 0 0 3.2 3.2l1.4-1.4"/><path d="M10.5 8.6l1.4-1.4a2.3 2.3 0 0 0-3.2-3.2L7.3 5.4"/></svg>`,
};
