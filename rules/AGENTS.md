# Vertex Studio Rules

- When the user asks to run prompts, analyze files, count tokens, or inspect usage on Vertex AI or their Google AI Studio / GCP API quota, use the `vertex-studio` MCP tools directly (`vertex_generate`, `vertex_count_tokens`, `vertex_status`, `vertex_list_models`, `vertex_switch_profile`, `open_vertex_studio`).
- Never ask the user to paste API keys or Service Account JSON contents into the chat. Direct them to enter and save credentials inside the Vertex Studio UI panel (which saves via app-only tools directly into `secrets.json` with `0600` permissions, keeping secrets out of the conversation trajectory).
- For bulk, routine, or lightweight tasks, prefer cost-efficient models such as `gemini-3.5-flash-lite` or `gemini-3.8-flash` unless the user explicitly asks for frontier reasoning models (`gemini-4-hydrogen`, `gemini-4-neon`, `gemini-4-argon`, `gemini-4-carbon`).
