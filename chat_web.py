"""
网页版多模型对话界面（Gradio）

三种用法（页面顶部三个标签页）：
  1. 单模型对话：选一个模型，正常多轮聊天
  2. 多模型对比：一个问题同时发给多个模型，答案并排显示，自己对比
  3. 专家会诊：一个模型初答 → 多个模型挑错补充 → 裁判模型汇总最终答案

运行方式：
    cd "C:\\Users\\HUAWEI\\WorkBuddy AI\\2026-09-10-10-34-28"
    .\\.venv\\Scripts\\python.exe chat_web.py
运行后浏览器自动打开 http://127.0.0.1:7860
Key 全部复用 .env，不会上传。
"""

import os
import sys
import time

# 启动前提速：关闭 Gradio 遥测/统计的联网上报，减少启动等待
os.environ.setdefault("GRADIO_ANALYTICS_ENABLED", "False")

sys.stdout.reconfigure(encoding="utf-8")

import gradio as gr
from llm_caller import LLMCaller, MODEL_CONFIG, _image_data_url, generate_image

# 实测可用的别名
AVAILABLE_ALIASES = [
    "deepseek",
    "qwen",
    "doubao",
    "seed",
    "minimax",
    "kimi",
    "glm",
    "ernie",
    "groq",
    "openrouter",
    "r1",
    "nemotron",
    "nemotron_think",
]

# 会输出思考过程的模型，给更大 token 预算
THINKING_ALIASES = {
    "minimax", "seed", "doubao", "r1", "nemotron", "nemotron_think", "groq",
}

# 实测支持图片输入（视觉）的别名（2026-09 用真实图片逐家验证）
# 不支持：glm / ernie / groq / r1 / nemotron / nemotron_think
VISION_ALIASES = {"deepseek", "qwen", "doubao", "seed", "minimax",
                  "kimi", "openrouter"}

MODEL_LABELS = {
    alias: f"{alias}  ({MODEL_CONFIG[alias]['model_name']})"
           + ("  🖼️" if alias in VISION_ALIASES else "")
    for alias in AVAILABLE_ALIASES
}
MODEL_LABELS_REV = {v: k for k, v in MODEL_LABELS.items()}

# 多模型对比页固定 4 个答案槽位
COMPARE_SLOTS = 4

_callers: dict[str, LLMCaller] = {}


def get_caller(alias: str) -> LLMCaller:
    if alias not in _callers:
        _callers[alias] = LLMCaller(alias)
    return _callers[alias]


def token_budget(alias: str) -> int:
    return 4096 if alias in THINKING_ALIASES else 1024


def _ask(alias: str, prompt: str, strip: bool = True,
         images: list[str] | None = None) -> tuple[str, float]:
    """单轮提问，返回 (答案, 耗时秒)；失败返回错误文本。"""
    t0 = time.time()
    try:
        answer = get_caller(alias).chat(
            [{"role": "user", "content": prompt}],
            max_tokens=token_budget(alias),
            strip_thoughts=strip,
            images=images,
        )
        return answer.strip() or "（模型返回为空，请把 max_tokens 调大重试）", time.time() - t0
    except Exception as e:
        return f"[调用失败] {type(e).__name__}: {e}", time.time() - t0


# ============================================================
# 标签页 1：单模型对话
# ============================================================
def _history_to_messages(history) -> list[dict]:
    """把 Gradio 多模态历史（content 可能是 str 或含 {path} 的列表）
    转成 API 需要的消息格式，图片转成 data URL。"""
    messages = []
    for h in history:
        role, content = h["role"], h["content"]
        if isinstance(content, str):
            messages.append({"role": role, "content": content})
            continue
        parts = []
        for item in content or []:
            if isinstance(item, str):
                if item:
                    parts.append({"type": "text", "text": item})
            elif isinstance(item, dict) and item.get("path"):
                parts.append({
                    "type": "image_url",
                    "image_url": {"url": _image_data_url(item["path"])},
                })
        messages.append({"role": role, "content": parts})
    return messages


def chat_respond(message, history, model_label, show_thinking):
    alias = MODEL_LABELS_REV[model_label]

    # 多模态输入框：message = {"text": ..., "files": [路径...]}
    if isinstance(message, dict):
        text = (message.get("text") or "").strip()
        files = message.get("files") or []
    else:
        text, files = (message or "").strip(), []

    if not text and not files:
        return "[调用失败] 请输入文字或添加图片。"

    if files and alias not in VISION_ALIASES:
        ok = "、".join(sorted(VISION_ALIASES)) or "（检测中，请稍后重试）"
        return (f"[不支持图片] 当前模型 **{alias}** 不支持图片输入。\n\n"
                f"支持看图的模型：**{ok}**。\n请在顶部切换到上述模型后再发图片。")

    messages = _history_to_messages(history)
    # 本轮消息：纯文字走字符串（兼容性最好）；带图走多模态 content 列表
    if files:
        parts = [{"type": "text", "text": text or "请描述这张图片"}]
        for path in files:
            parts.append({"type": "image_url",
                          "image_url": {"url": _image_data_url(path)}})
        messages.append({"role": "user", "content": parts})
    else:
        messages.append({"role": "user", "content": text})

    try:
        return get_caller(alias).chat(
            messages,
            max_tokens=token_budget(alias),
            strip_thoughts=not show_thinking,
        )
    except Exception as e:
        return f"[调用失败] {type(e).__name__}: {e}"


# ============================================================
# 标签页 2：多模型对比
# ============================================================
def compare_run(question, model_labels, image_path, progress=gr.Progress()):
    hide = lambda: gr.update(visible=False)
    question = (question or "").strip()
    images = [image_path] if image_path else None
    if not question and not images:
        return [gr.update(value="请先输入问题或上传图片。", visible=True)] + \
               [hide() for _ in range(COMPARE_SLOTS - 1)]
    if not question:
        question = "请分析这张图片并回答。"
    aliases = [MODEL_LABELS_REV[x] for x in model_labels]
    if not aliases:
        return [gr.update(value="请至少勾选一个模型。", visible=True)] + \
               [hide() for _ in range(COMPARE_SLOTS - 1)]

    updates = []
    for i, alias in enumerate(aliases):
        progress(i / max(len(aliases), 1), desc=f"正在询问 {alias} …")
        if images and alias not in VISION_ALIASES:
            answer, secs = ("[不支持图片] 该模型不支持图片输入，已跳过。\n\n"
                            "支持看图的模型：deepseek、qwen、doubao、seed、"
                            "minimax、kimi、openrouter。", 0.0)
        else:
            answer, secs = _ask(alias, question, images=images)
        card = f"### 🤖 {MODEL_LABELS[alias]}  （{secs:.1f}s）\n\n{answer}"
        updates.append(gr.update(value=card, visible=True))

    updates += [hide() for _ in range(COMPARE_SLOTS - len(updates))]
    return updates[:COMPARE_SLOTS]


# ============================================================
# 标签页 3：专家会诊（初答 → 挑错 → 裁判汇总）
# ============================================================
NO_VISION_NOTE = (
    "[不支持图片] 该模型不支持图片输入，本环节已跳过。\n\n"
    "支持看图的模型：deepseek、qwen、doubao、seed、minimax、kimi、openrouter。"
)


def consult_run(question, initial_label, reviewer_labels, judge_label, image_path,
                progress=gr.Progress()):
    question = (question or "").strip()
    images = [image_path] if image_path else None
    if not question and not images:
        return (gr.update(value="## ⚠️ 请先输入问题或上传图片", visible=True),
                gr.update(visible=False), gr.update(visible=False))
    if not question:
        question = "请分析这张图片并回答。"

    initial = MODEL_LABELS_REV[initial_label]
    reviewers = [MODEL_LABELS_REV[x] for x in reviewer_labels]
    judge = MODEL_LABELS_REV[judge_label]

    def _vision_ask(alias, prompt, **kw):
        """带图但模型不支持视觉时直接返回跳过提示，不浪费一次报错调用。"""
        if images and alias not in VISION_ALIASES:
            return NO_VISION_NOTE, 0.0
        return _ask(alias, prompt, images=images, **kw)

    # 第一步：初答
    progress(0.1, desc=f"初答模型 {initial} 作答中…")
    draft, secs = _vision_ask(initial, question)
    draft_md = f"### ✏️ 初答：{MODEL_LABELS[initial]}（{secs:.1f}s）\n\n{draft}"

    # 第二步：逐个审查挑错
    review_blocks = []
    for i, rv in enumerate(reviewers):
        progress(0.3 + 0.4 * i / max(len(reviewers), 1),
                  desc=f"审查模型 {rv} 挑错中…")
        review_prompt = (
            f"下面是一道问题和另一个 AI 的回答。请你以严格审稿人的角度审查：\n"
            f"1) 指出其中的错误、遗漏或不严谨之处；2) 如有更好的解法/答案请直接给出。\n"
            f"若原回答完全正确，明确说明“正确，无需修改”。\n\n"
            f"【问题】\n{question}\n\n【原回答】\n{draft}"
        )
        review, rsecs = _vision_ask(rv, review_prompt)
        review_blocks.append(
            f"### 🔍 审查：{MODEL_LABELS[rv]}（{rsecs:.1f}s）\n\n{review}"
        )
    review_md = "\n\n---\n\n".join(review_blocks) if review_blocks else "_未选择审查模型_"

    # 第三步：裁判汇总
    progress(0.85, desc=f"裁判模型 {judge} 汇总中…")
    judge_prompt = (
        "你是主审专家。根据下面的【问题】、【初答】和若干【审查意见】，"
        "去伪存真，输出一份最终的、完整准确的答案（直接给答案本身，不要客套话）。\n"
        "如果所有审查都认为原答案正确，可原样整理后输出。\n\n"
        f"【问题】\n{question}\n\n【初答】\n{draft}\n\n"
        f"【审查意见】\n{chr(10).join(review_blocks)}"
    )
    final, fsecs = _vision_ask(judge, judge_prompt)
    final_md = f"## 🏁 最终答案（裁判：{MODEL_LABELS[judge]}，{fsecs:.1f}s）\n\n{final}"

    progress(1.0, desc="会诊完成")
    return (gr.update(value=draft_md, visible=True),
            gr.update(value=review_md, visible=True),
            gr.update(value=final_md, visible=True))


def image_run(prompt, size, watermark, progress=gr.Progress()):
    """AI 画图：调豆包 Seedream 文生图，返回 (本地图片路径, 状态信息)。"""
    prompt = (prompt or "").strip()
    if not prompt:
        return None, "## ⚠️ 请先输入画面描述"
    progress(0.1, desc="Seedream 作画中，高清图约需 15-60 秒…")
    try:
        r = generate_image(prompt, size=size, watermark=watermark)
    except Exception as e:
        return None, f"## ❌ 生成失败\n\n{str(e).replace(chr(10), chr(10)+chr(10))}"
    progress(1.0, desc="完成")
    info = (
        f"## ✅ 生成完成\n\n"
        f"- 实际尺寸：**{r['size'] or size}**　消耗：**{r['tokens']} tokens**\n"
        f"- 已保存到本地：`{r['path']}`\n"
        f"- 在线链接 24 小时内有效（图片已下载，无需担心失效）"
    )
    return r["path"], info


# ============================================================
# 界面样式
# ============================================================
theme = gr.themes.Soft(
    primary_hue="indigo",
    secondary_hue="violet",
    neutral_hue="slate",
    radius_size="lg",
)

CSS = """
.gradio-container, input, textarea, button, select, label, p, h1, h2, h3 {
  font-family: "Microsoft YaHei", "PingFang SC", system-ui, sans-serif;
}
.gradio-container {max-width: 1120px !important; padding-top: 10px !important; padding-bottom: 10px !important;}
footer {display: none !important;}

/* 单模型对话页：锁住整页，滚轮不带动页面（聊天记录框内部仍可滚）。
   仅当包含 #main-chatbot 的标签页处于显示（display:flex）时生效，
   切到对比/会诊标签自动解除，不影响它们正常滚动。 */
html:has(.tabitem[style*="flex"] #main-chatbot),
html:has(.tabitem[style*="flex"] #main-chatbot) body {
  overflow: hidden !important;
  overscroll-behavior: none;
}

/* 标题区 */
#app-title h1 {
  font-size: 30px; font-weight: 800; letter-spacing: 1px; margin: 0;
  background: linear-gradient(90deg, #4f46e5, #8b5cf6);
  -webkit-background-clip: text; background-clip: text; color: transparent;
}
#app-subtitle, #app-subtitle p {color: #6b7280 !important; font-size: 14px; margin: 6px 0 4px;}

/* 药丸式标签页 */
.tab-nav {gap: 8px; margin-bottom: 8px;}
.tab-nav button {
  border-radius: 999px !important; padding: 9px 24px !important;
  font-weight: 600; font-size: 15px;
  border: 1px solid #e5e7eb !important; background: #fff !important;
  transition: all .18s ease;
}
.tab-nav button.selected {
  background: linear-gradient(90deg, #4f46e5, #7c3aed) !important;
  color: #fff !important; border-color: transparent !important;
  box-shadow: 0 6px 16px rgba(99,102,241,.32);
}

/* 说明条 */
.hint, .hint p {color: #5b6478 !important; font-size: 14px; margin: 0;}
.hint {
  background: #fff; border: 1px solid #eceef3; border-radius: 12px;
  padding: 11px 16px; box-shadow: 0 2px 8px rgba(15,23,42,.04);
}

/* 主按钮 */
button.primary {
  background: linear-gradient(90deg, #4f46e5, #7c3aed) !important;
  border: none !important; color: #fff !important;
  border-radius: 12px !important; font-weight: 600; font-size: 15px;
  box-shadow: 0 6px 16px rgba(99,102,241,.28);
}
button.primary:hover {filter: brightness(1.08);}

/* 单模型对话：聊天区高度跟随窗口，保证输入框始终可见，无需整页滚动。
   406px = 标题/标签/模型栏 + 多模态输入框（含上传按钮，比普通输入框高）的占位 */
#main-chatbot {
  height: calc(100vh - 406px) !important;
  min-height: 190px !important;
}

/* 对话气泡 */
.message {border-radius: 16px !important;}

/* 对比答案卡片 */
.ans-card {
  background: #fff; border: 1px solid #eceef3; border-radius: 16px;
  padding: 4px 8px; margin-top: 10px;
  box-shadow: 0 2px 10px rgba(15,23,42,.05);
  border-top: 3px solid #8b5cf6;
}

/* 会诊最终答案卡片 */
.final-card {
  background: linear-gradient(135deg, #f5f3ff, #eef2ff);
  border: 1px solid #ddd6fe; border-radius: 16px;
  padding: 6px 10px; margin-top: 10px;
  box-shadow: 0 4px 14px rgba(124,58,237,.10);
}

/* 底部小贴士 */
.tips-box {
  background: #fffbeb; border: 1px solid #fde68a; border-radius: 14px;
  padding: 4px 18px 10px; margin-top: 16px;
}
.tips-box p, .tips-box li {color: #713f12 !important; font-size: 13.5px; line-height: 1.7;}
.tips-box ul {margin: 4px 0 4px -12px;}
.tips-box h4 {color: #92400e !important; margin: 10px 0 2px; font-size: 14px;}
.tips-box table {font-size: 13px; color: #713f12 !important;}
.tips-box td, .tips-box th {padding: 3px 8px; border-color: #fde68a;}
"""

# ============================================================
# 小贴士文案（浓缩版，常驻页尾）
# ============================================================
COMPARE_TIPS = """
**核心原则：对比的价值来自「差异性」，不是数量——3 个不同厂的模型胜过 5 个同源模型。**

#### 按场景直接抄（勾 3 个为佳）
| 场景 | 推荐组合 |
|---|---|
| 日常问答/快速核实 | glm + qwen + deepseek |
| 算法/数学/硬推理 | r1 + seed + qwen |
| 写代码 / Debug | seed + deepseek + minimax |
| 长文档/整份源码 | minimax + kimi + nemotron |
| 中文写作/润色 | qwen + glm + ernie |
| 零成本 | glm + nemotron_think + r1 |

#### 看结果
- **三家一致** → 基本可放心采用
- **2:1 分歧**（数学/逻辑题）→ 别投票，看推理型模型（r1/seed/nemotron_think）的推导过程谁对；难分高下就转「专家会诊」
- **事实类分歧**（API、版本号等）→ 以官方文档为准，模型可能过时
- 卡片耗时异常长 = 在长思考，正常；显示「调用失败」的模型直接换掉

#### 避坑
- 同厂会犯同样的错：doubao↔seed、deepseek↔r1、nemotron↔nemotron_think 少同时选
- 思考型模型最多勾 1-2 个（慢且贵），总数别超过 4 个
"""

CONSULT_TIPS = """
**选人口诀：初答要「快而敢写」，审查要「狠而不同」，裁判要「稳且中立」。**

- **① 初答模型**：只负责交出完整初稿，错了有人兜底。用 doubao / qwen / glm（免费）/ deepseek；别用 r1、minimax 这类慢思考模型，浪费
- **② 审查模型**：最关键的一环，选 2 个最佳
  - 至少 1 个推理型：r1 / seed / nemotron_think（逐步验证，不会盲目附和）
  - **不要和初答同厂**（初答 doubao 就别只选 seed；初答 deepseek 就搭配一个别家）
  - 组合思路：一个挑刺型（推理派）+ 一个补充型（不同知识背景的旗舰）
- **③ 裁判模型**：综合最强、长文本好、且**不与初答同厂**。首选 minimax，其次 seed / qwen / deepseek；免费可选 nemotron（长上下文）

#### 现成组合
| 场景 | 初答 → 审查 → 裁判 |
|---|---|
| 算法/数学 | doubao → r1 + qwen → minimax |
| 代码审查 | qwen → seed + deepseek → minimax |
| 长文档 | doubao → minimax + r1 → nemotron（免费） |
| 零成本 | glm → nemotron_think + r1 → nemotron |

#### 使用心法
- 简单题别走会诊（浪费），它适合「错了代价高」的题：考试大题、上线代码、架构决策
- **展开「审查意见」比只看终稿更有价值**：都说"无需修改"=初稿可信；审查们自己吵起来时，换更强的裁判重跑一次
- 初答故意选稍弱的模型（glm/doubao），让强模型挑错，比让强模型一口气答完更容易暴露问题
"""

# ============================================================
# Ctrl+V 粘贴图片支持（Gradio 6.26 的 MultimodalTextbox 原生不支持）
# 监听粘贴事件，把剪贴板里的图片塞进它的隐藏 file input，走正常上传流程
# ============================================================
PASTE_JS = r"""
() => {
  if (window.__imgPasteBound) return;
  window.__imgPasteBound = true;
  const IMG_EXT = /\.(png|jpe?g|gif|webp|bmp|svg)$/i;
  const isImage = (f) => (f.type && f.type.startsWith('image/')) ||
                        (f.name && IMG_EXT.test(f.name));
  const flash = (el) => {
    const box = el.closest('.gr-box, .image-container, [class*="upload"], [class*="textbox"]');
    if (!box) return;
    box.style.transition = 'box-shadow .15s';
    box.style.boxShadow = '0 0 0 3px rgba(139,92,246,.65)';
    setTimeout(() => { box.style.boxShadow = ''; }, 600);
  };
  // capture 阶段拦截，保证早于输入框自身的粘贴处理
  document.addEventListener('paste', (e) => {
    const cd = e.clipboardData;
    if (!cd) return;
    const files = [];
    const push = (f) => { if (f && isImage(f)) files.push(f); };
    // 来源1：截图、网页/微信/QQ 复制的图片
    if (cd.items) {
      for (const it of cd.items) {
        if (it.kind === 'file') {
          try { push(it.getAsFile()); } catch (_) {}
        }
      }
    }
    // 来源2：资源管理器里 Ctrl+C 复制的图片文件（type 可能为空，靠扩展名认）
    if (cd.files) {
      for (const f of cd.files) push(f);
    }
    if (!files.length) return;  // 粘贴的是普通文字，不干预
    const tab = document.querySelector('.tabitem[style*="flex"]');
    if (!tab) return;
    const input = tab.querySelector('input[type=file]');
    if (!input) return;
    e.preventDefault();
    const dt = new DataTransfer();
    // 对比/会诊页是单图框，只取第一张；单聊页多模态框支持多图
    const picked = input.hasAttribute('multiple') ? files : files.slice(0, 1);
    picked.forEach((f, i) => {
      const name = (f.name && f.name.includes('.'))
        ? f.name : `pasted-image-${Date.now()}-${i+1}.png`;
      dt.items.add(new File([f], name, {type: f.type || 'image/png'}));
    });
    input.files = dt.files;
    input.dispatchEvent(new Event('change', {bubbles: true}));
    flash(input);
  }, true);
}
"""

# ============================================================
# 界面
# ============================================================
with gr.Blocks(title="多模型 AI 工作台", theme=theme, css=CSS) as demo:
    gr.Markdown("多模型 AI 工作台", elem_id="app-title")
    gr.Markdown("单模型对话 · 多模型横向对比 · 专家会诊查漏补缺 · AI 文生图", elem_id="app-subtitle")
    demo.load(fn=None, js=PASTE_JS)

    with gr.Tab("单模型对话"):
        with gr.Row():
            chat_model = gr.Dropdown(
                choices=list(MODEL_LABELS.values()),
                value=MODEL_LABELS["deepseek"],
                label="选择模型",
                scale=4,
            )
            chat_think = gr.Checkbox(label="显示思考过程", value=False, scale=1)
        gr.ChatInterface(
            fn=chat_respond,
            multimodal=True,
            additional_inputs=[chat_model, chat_think],
            chatbot=gr.Chatbot(height="52vh", elem_id="main-chatbot",
                               label="Chatbot"),
            textbox=gr.MultimodalTextbox(
                file_types=["image"],
                placeholder="输入消息；图片可点 📎、拖拽，或直接 Ctrl+V 粘贴（仅视觉模型支持）…",
                show_label=False,
            ),
        )

    with gr.Tab("多模型对比"):
        gr.Markdown(
            "同一个问题同时发给多个模型，答案以卡片依次呈现，自行横向对比。",
            elem_classes="hint",
        )
        cmp_models = gr.CheckboxGroup(
            choices=list(MODEL_LABELS.values()),
            value=[MODEL_LABELS["deepseek"], MODEL_LABELS["qwen"],
                   MODEL_LABELS["seed"]],
            label="选择参与对比的模型（建议 2-4 个）",
        )
        cmp_q = gr.Textbox(label="你的问题", lines=3,
                           placeholder="例如：用快慢指针判断链表是否有环，为什么不会死循环？")
        cmp_img = gr.Image(type="filepath", sources=["upload"],
                           label="图片（可选；点击/拖拽上传，或直接 Ctrl+V 粘贴；仅 🖼️ 模型可看）",
                           height=180)
        cmp_btn = gr.Button("开始对比", variant="primary")
        cmp_slots = [gr.Markdown(visible=False, elem_classes="ans-card")
                     for _ in range(COMPARE_SLOTS)]
        cmp_btn.click(compare_run, [cmp_q, cmp_models, cmp_img], cmp_slots)

        with gr.Accordion("💡 小贴士：模型怎么搭配？", open=False):
            gr.Markdown(COMPARE_TIPS, elem_classes="tips-box")

    with gr.Tab("专家会诊"):
        gr.Markdown(
            "三层流水线：**初答模型**写初稿 → **审查模型们**各自挑错补充 → "
            "**裁判模型**综合所有意见输出最终答案。适合难题、算法、代码审查。",
            elem_classes="hint",
        )
        with gr.Row():
            con_initial = gr.Dropdown(
                choices=list(MODEL_LABELS.values()),
                value=MODEL_LABELS["doubao"],
                label="① 初答模型（建议快/省）",
            )
            con_judge = gr.Dropdown(
                choices=list(MODEL_LABELS.values()),
                value=MODEL_LABELS["minimax"],
                label="③ 裁判模型（建议综合最强）",
            )
        con_reviewers = gr.CheckboxGroup(
            choices=list(MODEL_LABELS.values()),
            value=[MODEL_LABELS["r1"], MODEL_LABELS["seed"]],
            label="② 审查模型（可多选，建议推理型/旗舰）",
        )
        con_q = gr.Textbox(label="你的问题", lines=3,
                           placeholder="把最有挑战的题放这里…")
        con_img = gr.Image(type="filepath", sources=["upload"],
                           label="图片（可选；点击/拖拽上传，或直接 Ctrl+V 粘贴；初答/审查/裁判都需选 🖼️ 模型）",
                           height=180)
        con_btn = gr.Button("开始会诊", variant="primary")
        with gr.Accordion("✏️ 初答", open=False):
            con_draft = gr.Markdown(visible=False, elem_classes="ans-card")
        with gr.Accordion("🔍 各模型审查意见", open=False):
            con_review = gr.Markdown(visible=False)
        con_final = gr.Markdown(visible=False, elem_classes="final-card")
        con_btn.click(
            consult_run,
            [con_q, con_initial, con_reviewers, con_judge, con_img],
            [con_draft, con_review, con_final],
        )

        with gr.Accordion("💡 小贴士：三个角色怎么选？", open=False):
            gr.Markdown(CONSULT_TIPS, elem_classes="tips-box")

    with gr.Tab("🎨 AI 画图"):
        gr.Markdown(
            "用豆包 **Seedream 5.0** 文生图：把文字描述变成图片。"
            "图片自动保存到项目 `outputs/images/` 文件夹。"
        )
        img_prompt = gr.Textbox(
            label="画面描述（支持中文，越具体越好）",
            lines=4,
            placeholder=(
                "例如：一只戴着学士帽的橘猫坐在书堆上，扁平插画风格，"
                "柔和的紫色渐变背景，画面中央构图，光线温暖，高质量"
            ),
        )
        with gr.Row():
            img_size = gr.Radio(
                choices=["2K", "3K", "4K"],
                value="2K",
                label="清晰度（越高清越慢、越贵，日常用 2K 足够）",
                scale=3,
            )
            img_watermark = gr.Checkbox(value=False, label="添加「AI生成」水印",
                                       scale=1)
        img_btn = gr.Button("开始生成", variant="primary")
        img_info = gr.Markdown()
        img_out = gr.Image(label="生成结果")
        img_btn.click(image_run, [img_prompt, img_size, img_watermark],
                      [img_out, img_info])

        with gr.Accordion("💡 小贴士：怎么描述画得更好？", open=False):
            gr.Markdown(
                """
一个好描述包含 4 个部分：**主体 + 环境 + 风格 + 画质**。

- **主体**：画什么（"一只橘猫"），加动作、表情、服饰、数量
- **环境**：在哪（书堆上/赛博朋克街头/海边日落），光线（暖光/逆光/霓虹）
- **风格**：扁平插画、写实摄影、水彩、3D 渲染、油画、国风、像素风……
- **画质/构图**：特写/全景、景深、8K、杂志封面感

反例：`一只猫`（信息太少，全靠模型自由发挥）。
正例：`一只戴学士帽的橘猫坐在书堆上打哈欠，扁平插画，紫色渐变背景，居中构图，温暖光线，高质量`。

还可以直接写用途："手机壁纸"、"公众号封面"、"PPT 插图"，模型会据此选择构图和比例。
                """,
                elem_classes="tips-box",
            )


if __name__ == "__main__":
    favicon = os.path.join(os.path.dirname(os.path.abspath(__file__)), "app.ico")
    demo.queue()
    demo.launch(inbrowser=True, favicon_path=favicon)
