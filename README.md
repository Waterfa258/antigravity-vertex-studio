# Vertex Studio for Antigravity

一个面向 Antigravity 的双模式 **Vertex AI + Google AI Studio** 交互工作台与 MCP 工具集插件（参考 `colab-monitor` 的 `uv` Python MCP Server + `@modelcontextprotocol/ext-apps` 单文件 HTML 架构）：

- **双模式自由切换**：
  - **Vertex AI (`vertex_ai`)**：接入你的 Google Cloud 项目（支持 `gcloud` ADC 本地凭证或 Service Account JSON 密钥），Region 支持 `global` / `us-central1` 等。
  - **Google AI Studio (`ai_studio`)**：接入你的 Gemini API Key（适合消耗 Google AI Ultra 5x 每月赠送的 \$40 开发者赠金），密钥仅保存在本地 `secrets.json`（文件权限 `0600`），不会进入对话上下文。
- **交互式 Playground 面板**（支持右侧辅助面板 `+` 菜单及左侧边栏全屏视图）：
  - 流式输出、Thinking 思考过程折叠展示、`thinking_level` (`minimal`/`low`/`medium`/`high`/`xhigh`)
  - Temperature / Top-P / Max Output Tokens / System Instruction
  - Google 搜索联网（Grounding）与强制 JSON / JSON Schema 结构化输出
  - 多模态与本地文件附件上传、一键把结果「附带到下次对话」或「发送到主对话」
- **Agent 可调用的 MCP 工具**：
  - `open_vertex_studio`：打开交互式面板
  - `vertex_status`：查看配置状态与本月用量汇总
  - `vertex_list_models`：查看内置模型费率目录或在线拉取可用模型
  - `vertex_generate`：让 Antigravity Agent 调用你配置好的 Vertex AI / AI Studio 额度执行推理或分析本地文件
  - `vertex_count_tokens`：估算输入 Token 与费用
  - `vertex_switch_profile`：切换当前激活配置
- **本地用量与费用估算**：按月、按配置（区分 GCP Vertex AI 与 AI Studio）、按模型、按来源（面板 vs Agent）统计 Token 与估算美元花费。

## 快速配置

### 1. Vertex AI（Google Cloud 项目）
1. 在终端登录本地 ADC 凭证并开启项目的 Vertex AI API：
   ```bash
   gcloud auth application-default login
   gcloud services enable aiplatform.googleapis.com --project YOUR_PROJECT_ID
   ```
2. 在 Antigravity 打开 **Vertex Studio** 面板 -> **配置与连接** -> **+ 新增 Vertex AI**，填写 GCP Project ID（Region 推荐选 `global`）并点击 **测试连接**。

### 2. Google AI Studio（消耗 Ultra 每月 \$40 赠金）
1. 在 [Google AI Studio](https://aistudio.google.com/) 领取每月赠金并生成对应项目的 API Key。
2. 在 Vertex Studio 面板 -> **配置与连接** -> **+ 新增 AI Studio**，填入 API Key（默认月度预算建议设为 `40`）并测试连接。

## 本地开发与测试

```bash
# 安装 / 更新 Python 服务端依赖并运行单元测试
uv --directory server sync --extra dev
uv --directory server run pytest -v

# 构建单文件前端 UI（ui/dist/dashboard.html）
npm --prefix ui install
npm --prefix ui run typecheck
npm --prefix ui run build
```
