---
name: vertex-studio
description: Dual-mode Vertex AI (GCP ADC / Service Account) and Google AI Studio (API Key) workbench and MCP tools for Antigravity. Use when the user asks to open Vertex Studio, configure or switch Vertex AI / AI Studio profiles, test connections, run prompts or analyze local files via Gemini models, generate Flow-style images (Nano Banana), videos (Omni 1.2 Flash / Veo 3.1), or music (Lyria 3.5) on their Google Cloud or AI Studio quota, count tokens, or inspect token and USD cost usage.
---

# Vertex Studio

Vertex Studio provides both an interactive MCP App workbench (side pane & full-page sidebar) and model-callable MCP tools powered by the unified `google-genai` SDK, supporting two backends:

1. **Vertex AI (`vertex_ai`)**: Uses Google Cloud Project + Region (`global`, `us-central1`, etc.) with Application Default Credentials (`gcloud auth application-default login`) or a Service Account JSON file.
2. **Google AI Studio (`ai_studio`)**: Uses a personal Gemini API key stored privately in `secrets.json` (mode `0600`), supporting Free Tier, Pay-As-You-Go, and Google AI developer credits.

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
- `vertex_generate_image(prompt, model="", aspect_ratio="16:9", image_size="1K", reference_images=None, output_path="", profile="")`: Generates images or storyboards using Nano Banana / Gemini image models, saving PNG/JPEG files locally (by default into the configured Media Studio directory).
- `vertex_generate_video(prompt, model="", aspect_ratio="16:9", resolution="720p", duration_sec=8, first_frame="", last_frame="", reference_images=None, extend_video="", previous_interaction_id="", generate_audio=True, output_path="", profile="")`: Generates or extends videos using Gemini Omni 1.2 Flash (`ai_studio`) or Veo 3.1 (`vertex_ai`), supporting first/last frame transitions, reference ingredients, and video extension.
- `vertex_generate_music(prompt, model="lyria-3.5", reference_images=None, output_path="", profile="")`: Generates music or 30s audio clips with optional lyrics and up to 10 reference images via Lyria 3.5 / Lyria 3 Clip.
