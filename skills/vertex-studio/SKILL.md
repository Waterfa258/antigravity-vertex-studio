---
name: vertex-studio
description: Dual-mode Vertex AI (GCP ADC / Service Account) and Google AI Studio (API Key) workbench and MCP tools for Antigravity. Use when the user asks to open Vertex Studio, configure or switch Vertex AI / AI Studio profiles, test connections, run prompts or analyze local files via Gemini models on their Google Cloud or AI Studio quota, count tokens, or inspect token and USD cost usage.
---

# Vertex Studio

Vertex Studio provides both an interactive MCP App workbench (side pane & full-page sidebar) and model-callable MCP tools powered by the unified `google-genai` SDK, supporting two backends:

1. **Vertex AI (`vertex_ai`)**: Uses Google Cloud Project + Region (`global`, `us-central1`, etc.) with Application Default Credentials (`gcloud auth application-default login`) or a Service Account JSON file.
2. **Google AI Studio (`ai_studio`)**: Uses a personal Gemini API key stored privately in `secrets.json` (mode `0600`), ideal for spending Google AI Pro/Ultra monthly developer credits (\$10 / \$40 / \$100).

## Auth Setup Reminders

- **Vertex AI (ADC)**: Tell the user to run in their terminal:
  ```bash
  gcloud auth application-default login
  gcloud services enable aiplatform.googleapis.com --project <PROJECT_ID>
  ```
- **Google AI Studio (API Key)**: Never ask the user to paste raw API keys into the chat! Ask them to open the Vertex Studio panel -> **配置与连接 (Profiles)** tab and save the key there (app-only tools keep secrets out of the conversation trajectory).

## Available Model Tools

- `open_vertex_studio()`: Opens the interactive Vertex Studio Playground, Profile Manager, and Usage Monitor UI.
- `vertex_status()`: Inspects active and saved profiles (credentials masked), local env detection hints, and current-month Token & USD spend summary.
- `vertex_list_models(profile="", live=False)`: Lists available Gemini models with context limits, thinking levels, and paid-tier pricing (set `live=True` to query live models from the active endpoint).
- `vertex_generate(prompt, model="", system_instruction="", file_paths=None, profile="", temperature=None, top_p=None, max_output_tokens=None, thinking_level="", include_thoughts=False, json_mode=False, response_schema="", google_search=False)`: Runs a prompt (optionally with local text/code/image/PDF files) on the active or selected profile and records token & cost usage.
- `vertex_count_tokens(prompt, model="", system_instruction="", file_paths=None, profile="")`: Estimates input token count and projected input cost before running a large prompt.
- `vertex_switch_profile(profile)`: Switches the active default profile by profile ID or label.
