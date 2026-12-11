# Changelog

All notable changes to **Vertex Studio** will be documented in this file.

## [0.3.0] - 2026-12-11

### Added
- **Flow-Style Media Studio Tab (`媒体创作`)**:
  - **Storyboard & Character Image Generation**: Support for `gemini-nano-banana-2.1`, `gemini-3.1-flash-image`, `gemini-3.1-flash-lite-image`, and `gemini-3-pro-image` with aspect ratio (`16:9` / `9:16` / `1:1` / etc.), resolution (`1K` / `2K` / `4K`), and up to 6 reference images.
  - **AI Video Generation**: Dual-backend video pipeline routing automatically between **Gemini Omni 1.2 Flash** (`gemini-omni-1.2-flash` on Google AI Studio via `interactions.create`) and **Veo 3.1** (`veo-3.1-generate-001` / `veo-3.1-fast-generate-001` on Vertex AI via `models.generate_videos`), supporting First Frame, First+Last Frame transitions, Reference Ingredients, Video Extension, and native audio toggle.
  - **AI Music Generation**: Support for `lyria-3.5` and `lyria-3-clip-preview` with lyrics/structure guidance and up to 10 reference images.
  - **Storyboard Chaining & Local Auto-Save**: Generated images can be chained in one click into `设为首帧`, `设为尾帧`, `+ 参考图`, or `看图配乐`; generated videos support `续写镜头`; all outputs auto-save to a configurable local directory (default `~/Downloads/vertex-studio-media/`) with chunked base64 Blob in-panel preview/playback.
- **New MCP Tools**: Added 3 Model+App tools (`vertex_generate_image`, `vertex_generate_video`, `vertex_generate_music`) and 4 App-only tools (`app_media_job`, `app_get_media_chunk`, `app_delete_media`, `app_set_media_dir`), plus `media_studio` source breakdown in Usage tracking.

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
