# AI Workbench · 多模型 AI 对话工作台

一个本地运行的「多模型对比」工作台：把 DeepSeek、豆包、通义千问、GPT、Kimi、Claude、Gemini、GLM 等大模型的 API 统一到一个接口，再通过网页界面同时问多个模型，让它们互相挑错、最后由裁判模型汇总答案。

## 功能

- **单模型对话**：选一个模型，正常多轮聊天，支持图片输入
- **多模型对比**：同一个问题同时发给多个模型，答案并排显示
- **专家会诊**：一个模型初答 → 多个模型挑错补充 → 裁判模型汇总最终答案
- **统一调用层**：`llm_caller.py` 把 8 家厂商的 API 差异封装成一个 `chat(model_name, messages) -> str`
- **命令行版**：`chat_cli.py`，不想开浏览器时直接在终端对话
- **C++ 客户端**：`cpp/` 下是纯 C++ 调用 OpenAI 兼容接口的示例（cpr + nlohmann/json）
- **启动脚本**：`启动AI工作台.bat` 一键起服务并打开浏览器，端口被占时自动清理残留进程

## 支持的模型

| 简称 | 厂商 | 默认模型 |
|------|------|----------|
| deepseek | DeepSeek | deepseek-chat |
| doubao | 火山方舟 | doubao-seed-2-1-turbo |
| seed | 火山方舟 | doubao-seed-2-1-pro |
| qwen | 阿里云百炼 | qwen-plus |
| openai | OpenAI | gpt-4o-mini |
| kimi | 月之暗面 | kimi-k2.6 |
| glm | 智谱 AI | glm-4-flash |
| claude / gemini | Anthropic / Google | 按需配置 |

具体模型名在 `llm_caller.py` 顶部的 `MODEL_CONFIG` 里改。

## 目录结构

```
AI工作台/
├── chat_web.py          # Gradio 网页界面（单模型 / 多模型对比 / 专家会诊）
├── chat_cli.py          # 命令行对话版
├── llm_caller.py        # 统一大模型调用器（8 家厂商 + 图片编码）
├── test_all_models.py   # 批量测试哪些模型 Key 可用
├── cpp/                 # C++ 调用示例（CMake 工程）
├── app.ico              # 图标
├── requirements.txt
├── .env.template        # 环境变量模板（复制为 .env 后填 Key）
└── 启动AI工作台.bat      # Windows 一键启动脚本
```

## 快速开始

1. 安装依赖（建议用虚拟环境）：

```bash
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
```

2. 配置 Key：复制 `.env.template` 为 `.env`，只填你要用的那几家即可，没填的模型会自动跳过。

3. 启动：

```bash
python chat_web.py
```

或者直接双击 `启动AI工作台.bat`，浏览器会打开 `http://127.0.0.1:7860`。

4. 命令行版：

```bash
python chat_cli.py
```

5. 测试 Key 是否生效：

```bash
python test_all_models.py
```

## 安全说明

- `.env` 已写入 `.gitignore`，**不会**被提交；仓库里只有 `.env.template` 空模板。
- 虚拟环境 `.venv/`、生成图片 `outputs/`、IDE 配置 `.idea/` 同样已忽略。
- 如果曾经把 Key 写进过代码或提交记录，请立刻去各平台后台吊销并重新生成。

## 技术要点

- `llm_caller.py` 对 openai / anthropic / google-generativeai 三个重型 SDK 做懒加载，只启动网页界面时不用等它们导入。
- 除 `claude` / `gemini` 外，其余厂商都走 OpenAI 兼容协议，只差 `base_url` 和 Key，所以统一成一张配置表。
- 网页端基于 Gradio，三种模式分别对应三个 Tab。
