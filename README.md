<div align="center">

<img src="assets/logo.svg" alt="Vertex Studio Logo" width="88" height="88" />

<h1>Vertex Studio</h1>

<p>
  <strong>面向 Antigravity 的双模式 Vertex AI 与 Google AI Studio 工作台插件</strong><br />
  <sub>GCP ADC / Service Account · AI Studio API Key · 流式 Playground · Flow 风格媒体创作室 · 本地 0600 密钥隔离 · 用量估算</sub>
</p>

<p>
  <a href="https://github.com/Waterfa258/antigravity-vertex-studio/tags">
    <img src="https://img.shields.io/badge/version-v0.3.0-1a73e8?style=flat-square" alt="Version" />
  </a>
  <a href="https://antigravity.google/">
    <img src="https://img.shields.io/badge/Antigravity-Plugin%20%2B%20MCP%20App-4285f4?style=flat-square&logo=google&logoColor=white" alt="Antigravity Plugin" />
  </a>
  <a href="https://www.python.org/">
    <img src="https://img.shields.io/badge/Python-3.12%2B-3776ab?style=flat-square&logo=python&logoColor=white" alt="Python 3.12+" />
  </a>
  <a href="https://docs.astral.sh/uv/">
    <img src="https://img.shields.io/badge/managed%20by-uv-de5fe9?style=flat-square" alt="uv" />
  </a>
  <a href="LICENSE">
    <img src="https://img.shields.io/badge/license-MIT-16a34a?style=flat-square" alt="MIT License" />
  </a>
  <a href="https://github.com/Waterfa258/antigravity-vertex-studio/stargazers">
    <img src="https://img.shields.io/github/stars/Waterfa258/antigravity-vertex-studio?style=flat-square&color=f59e0b" alt="GitHub Stars" />
  </a>
</p>

<p>
  <a href="#-为什么选择-vertex-studio">✨ 核心亮点</a> &nbsp;·&nbsp;
  <a href="#-工作原理">🏗️ 架构原理</a> &nbsp;·&nbsp;
  <a href="#-快速安装">📦 快速安装</a> &nbsp;·&nbsp;
  <a href="#-后端接入配置">🔐 接入指南</a> &nbsp;·&nbsp;
  <a href="#-内置-mcp-工具一览">🧰 工具清单</a> &nbsp;·&nbsp;
  <a href="#-english-summary">🌐 English</a>
</p>

</div>

---

## ✨ 为什么选择 Vertex Studio

| 能力模块 | 痛点解决与体验亮点 |
| :--- | :--- |
| 🔀 **双模式统一接入** | 基于官方 [`google-genai`](https://pypi.org/project/google-genai/) 统一 SDK，一套面板同时兼容 **Google Cloud Vertex AI**（ADC / Service Account）与 **Google AI Studio**（API Key），顶部下拉框一键热切换 |
| 💬 **原生内嵌 Playground** | 支持 Antigravity 右侧辅助面板（`aux_pane`）与左侧边栏全屏（`global`）双入口；支持流式输出、Thinking 思考过程折叠、`thinking_level` (`minimal`–`xhigh`)、Temperature / Top-P / System Instruction 调节 |
| 🎬 **Flow 风格媒体创作室** | 内置分镜生图（Nano Banana）、视频生成（AI Studio `gemini-omni-1.2-flash` / Vertex AI `veo-3.1` 首尾帧转场与镜头续写）及 AI 配乐（`lyria-3.5` 看图配乐）；支持画廊一键串联首帧/尾帧/参考图、本地目录自动落盘与面板内分块试听播放 |
| 🔍 **联网检索与结构化输出** | 一键开启 **Google Search Grounding**（附带可点击引用来源）与 **JSON Mode / JSON Schema** 结构化约束，支持拖拽上传代码、文档、图片与 PDF 附件 |
| 🔗 **与 Antigravity 主对话联动** | 模型的优质回复可一键 **「附带到下次对话」**（`updateModelContext`）或 **「发送到主对话」**（`sendMessage`），把重型分析或特定模型推理拆给自己的云端配额处理 |
| 🤖 **Agent 可调用的工具箱** | Antigravity Agent 可直接调用 `vertex_generate`、`vertex_count_tokens` 等工具，按你的指令把代码审查、长文档总结或批量提取路由到你自己的 GCP / AI Studio 账单 |
| 🔒 **0600 本地密钥隔离** | API Key 通过仅面板可见的 `app`-only 工具写入本地 `secrets.json`（POSIX `0600` 权限），**绝不写入 `settings.json`，绝不进入 Agent 对话上下文或日志** |
| 📊 **多维度用量与预算估算** | 按月、按配置（区分 Vertex AI 与 AI Studio）、按模型、按来源（面板 vs Agent）统计 Token 与估算美元花费，支持按需设置可选月度预算参考线 |

---

## 🏗️ 工作原理

```mermaid
flowchart LR
    A["Antigravity Agent / 侧边栏面板"] <-->|"MCP (stdio) + MCP App UI"| B["Vertex Studio Server"]
    B -->|"读取脱敏配置与 0600 密钥"| C["本地 Plugin Data (settings / secrets / sessions / usage / media)"]
    B <-->|"vertexai=True (Gemini / Nano Banana / Veo 3.1 / Lyria)"| D["Google Cloud Vertex AI"]
    B <-->|"vertexai=False (Gemini / Nano Banana / Omni 1.2 / Lyria)"| E["Google AI Studio (Gemini Developer API)"]
```

---

## 📦 快速安装

> [!NOTE]
> **环境要求**：已安装 [Antigravity](https://antigravity.google/) 与 [`uv`](https://docs.astral.sh/uv/getting-started/installation/)（跨平台自动管理 Python 3.12+ 依赖）。仓库已预构建单文件产物 `ui/dist/dashboard.html`，普通用户**无需安装 Node.js**。

### 方式一：发给 Antigravity 自动安装（推荐）

把下面这段话直接发送给 Antigravity，让它帮你拉取并重载插件：

> 帮我把 GitHub 仓库 `https://github.com/Waterfa258/antigravity-vertex-studio.git` 作为 Antigravity 插件安装到 `~/.gemini/config/plugins/vertex-studio`（如果目录已存在请先拉取更新），并在 Antigravity 中刷新加载 `vertex-studio_vertex`。

### 方式二：手动克隆安装

```bash
git clone https://github.com/Waterfa258/antigravity-vertex-studio.git ~/.gemini/config/plugins/vertex-studio
```

然后重启 Antigravity（或在设置中的 **MCP Servers** 刷新 `vertex-studio_vertex`），即可在左侧边栏或右侧辅助面板 `+` 菜单中看到 **Vertex Studio**。

---

## 🔐 后端接入配置

### 1. Vertex AI（使用 Google Cloud 项目配额）

适合需要指定 GCP Project、Region（最新 Gemini 4 系列推荐选 `global`）或使用企业/云项目结算的用户：

1. 在本机安装并初始化 [`gcloud` CLI](https://cloud.google.com/sdk/docs/install)，登录本地默认凭证（ADC）并开启 Vertex AI API：
   ```bash
   gcloud auth application-default login
   gcloud services enable aiplatform.googleapis.com --project YOUR_PROJECT_ID
   ```
2. 打开 **Vertex Studio -> 配置与连接 -> + Vertex AI**，填入 GCP Project ID（或导出 Service Account JSON 路径），点击 **测试连接** 确认连通。

### 2. Google AI Studio（使用 Gemini API Key）

适合 Free Tier 原型验证、按量付费账单或消耗 Google AI 开发者促销赠金：

1. 前往 [Google AI Studio API Keys](https://aistudio.google.com/apikey) 创建并复制 API Key。
2. 打开 **Vertex Studio -> 配置与连接 -> + AI Studio**，将 Key 粘贴到密码输入框中保存（密钥仅存本地 `secrets.json`，不会出现在对话记录里），点击 **测试连接** 即可开始使用。

---

## 💬 对话使用示例

- *“打开 Vertex Studio 面板，帮我检查当前配置与本月估算用量。”*
- *“先用 Vertex Studio 估算一下分析 `server/engine.py` 需要多少输入 Token。”*
- *“用 Vertex Studio 调用 `gemini-3.8-flash` 帮我总结这几个文件，并按 JSON 格式返回接口清单。”*
- *“用 Vertex Studio 生成一张赛博朋克霓虹雨夜电影感 16:9 分镜图，再基于它生成一段 6 秒推镜视频并配乐。”*
- *“把 Vertex Studio 的默认激活配置切换到 AI Studio。”*

---

## 🧰 内置 MCP 工具一览

### Agent 可调用工具（Model + App）

| 工具名 | 用途 |
| :--- | :--- |
| `open_vertex_studio` | 打开交互式 Vertex Studio 面板（侧边栏辅助面板与全屏视图） |
| `vertex_status` | 查看当前与已保存的配置状态（脱敏）、本机环境提示与本月用量汇总 |
| `vertex_list_models` | 列出内置模型目录与参考费率，支持 `live=True` 在线拉取当前端点可用模型 |
| `vertex_generate` | 使用指定或当前激活配置运行提示词（支持本地 `file_paths`、Thinking、Search Grounding 与 JSON Schema） |
| `vertex_count_tokens` | 预先计算提示词及本地文件附件的输入 Token 数与预估成本 |
| `vertex_switch_profile` | 按配置 ID 或名称热切换当前默认激活的配置 |
| `vertex_generate_image` | 使用 Nano Banana 等模型生成或编辑分镜图（支持参考图、比例与分辨率，默认保存到媒体目录） |
| `vertex_generate_video` | 使用 `gemini-omni-1.2-flash`（AI Studio）或 `veo-3.1`（Vertex AI）生成/续写视频，支持首尾帧转场与参考图 |
| `vertex_generate_music` | 使用 `lyria-3.5` / `lyria-3-clip-preview` 根据风格提示、分段歌词及最多 10 张参考图创作音乐 |

### 面板专用工具（App-only，对模型不可见）

`app_get_snapshot`、`app_save_profile`、`app_delete_profile`、`app_test_profile`、`app_chat_job`、`app_manage_session`、`app_clear_usage`、`app_media_job`、`app_get_media_chunk`、`app_delete_media`、`app_set_media_dir` —— 确保 API Key 与实时交互/媒体二进制数据隔离在面板与本地服务端之间。

> [!NOTE]
> Google Flow 网页端产品（`labs.google/flow`）本身未开放公共 API，面板中的 **媒体创作室** 底层调用你的 **Vertex AI / Google AI Studio API 配额**（扣减对应云端或 API 账单，而非网页端 Flow Credits）；面板右上角同时保留了前往 Flow 网页版的快捷入口。

---

## 🛠️ 本地开发与测试

```bash
# 1. 安装 Python 服务端依赖并运行单元测试
uv --directory server sync --extra dev
uv --directory server run pytest -v

# 2. 修改 ui/src/ 后进行类型检查与单文件 HTML 构建
npm --prefix ui install
npm --prefix ui run typecheck
npm --prefix ui run build
```

---

## 🌐 English Summary

**Vertex Studio** is a dual-mode Antigravity plugin and MCP App workbench built on the unified `google-genai` SDK:

- **Dual Backend**: Seamlessly switch between **Google Cloud Vertex AI** (`gcloud` ADC or Service Account JSON) and **Google AI Studio** (Gemini API Key).
- **Integrated Playground**: Side-pane and full-page UI featuring streaming responses, collapsible thinking summaries, `thinking_level` control, Google Search grounding, JSON Schema structured output, file attachments, and one-click Antigravity context/message bridging.
- **Flow-Style Media Studio**: Generate storyboard images (Nano Banana), videos (Gemini Omni 1.2 Flash on AI Studio or Veo 3.1 on Vertex AI with first/last frame transitions, ingredients, and extension), and AI music (Lyria 3.5), with local auto-save (`~/Downloads/vertex-studio-media/`) and in-panel chunked playback. *(Note: Media Studio engines run on your configured Vertex AI / AI Studio API quota, not consumer web Flow Credits.)*
- **Security First**: API keys are handled exclusively via app-only tools and persisted locally in `secrets.json` (`0600` permissions), never entering the chat trajectory.
- **Usage & Cost Tracking**: Local breakdown by month, profile, model, and source (`Playground` vs `Media Studio` vs `Agent`), with optional monthly budget alerts.
