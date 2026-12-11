# Changelog

All notable changes to **Vertex Studio** will be documented in this file.

## [0.2.0] - 2026-12-11

### Added
- **Public UI Overhaul**:
  - Redesigned top header with SVG brand mark, compact subtitle, quick profile switcher pill, monthly spend pill, and 3-tab segmented navigation bar.
  - Elevated Onboarding Hero cards with checkmark lists and top accent bars for Vertex AI and Google AI Studio.
  - Floating Playground Composer Box with integrated attachment toolbar, clickable model/thinking summary chip, 3 starter prompt chips on empty threads, and custom pill toggle switches in the parameters drawer.
  - Segmented Backend Mode switcher and optional monthly budget preset pills (`不设上限 / $10 / $40 / $100 / $300`) in Profile management.
  - Hero Bento KPI grid, proportional mini-bars, and segmented source filters (`全部 / Playground / Agent`) in the Usage dashboard.
- **Open-Source Release Docs**: Added `LICENSE` (MIT), `CHANGELOG.md`, and comprehensive public `README.md` with bilingual summary.

### Changed
- Standardized profile defaults (`monthly_budget_usd` defaults to `0.0` / optional unless specified) and removed account-specific wording across UI, metadata, skills, and tests.

## [0.1.0] - 2026-12-11

### Added
- Initial release of **Vertex Studio** dual-mode Antigravity plugin (`vertex_ai` + `ai_studio`) built on `google-genai` and `@modelcontextprotocol/ext-apps`.
- Interactive Playground with streaming responses, thinking summaries, Google Search grounding, JSON Schema structured output, file attachments, and Antigravity conversation linkage.
- Local `0600` `secrets.json` credential isolation, multi-profile switching, session persistence, and monthly token/USD cost estimation.
- 6 model-callable MCP tools and 7 app-only UI tools.
