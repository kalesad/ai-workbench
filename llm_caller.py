"""
大模型 API 统一调用器
支持：DeepSeek、豆包、千问、GPT/OpenAI、Kimi、Claude、Gemini、GLM
统一接口：chat(model_name, messages) -> str
"""

import os
import re
import json
import time
import base64
import tempfile
import mimetypes
import urllib.request
import urllib.error
from dotenv import load_dotenv

# 注意：openai / anthropic / google.generativeai 三个重型 SDK 全部懒加载
# （在 LLMCaller.__init__ 里按 provider 按需导入），
# 这样仅启动网页界面时不用白等 5 秒多的导入时间。

load_dotenv()


def _encode_image(path: str) -> tuple[str, str]:
    """读取本地图片，返回 (mime_type, base64 字符串)。"""
    mime, _ = mimetypes.guess_type(path)
    if not mime or not mime.startswith("image/"):
        mime = "image/png"
    with open(path, "rb") as f:
        return mime, base64.b64encode(f.read()).decode()


def _image_data_url(path: str) -> str:
    """本地图片 → OpenAI 兼容接口用的 data URL。"""
    mime, b64 = _encode_image(path)
    return f"data:{mime};base64,{b64}"

# ============================================================
# 思考块清洗：思考型模型（MiniMax-M3、DeepSeek-R1、Nemotron 等）
# 会在正文前输出 <think>…</think> 内部推理，默认自动去除
# ============================================================
_THINK_CLOSED_RE = re.compile(
    r"<think(?:\s[^>]*)?>.*?</think(?:\s[^>]*)?>", re.DOTALL | re.IGNORECASE
)
_THINK_UNCLOSED_RE = re.compile(
    r"^\s*<think(?:\s[^>]*)?>.*\Z", re.DOTALL | re.IGNORECASE
)


def strip_thinking(text: str) -> str:
    """去掉回复里的 <think>…</think> 思考块（含被 max_tokens 截断的未闭合块）。"""
    if not text:
        return text
    text = _THINK_CLOSED_RE.sub("", text)
    text = _THINK_UNCLOSED_RE.sub("", text)
    return text.strip()

# ============================================================
# 配置表：所有模型的基础参数
# ============================================================
MODEL_CONFIG = {
    "deepseek": {
        "provider": "openai_compatible",
        "base_url": "https://api.deepseek.com",
        "api_key_env": "DEEPSEEK_API_KEY",
        "model_name": "deepseek-chat",
    },
    # 豆包 / Seed 都是字节跳动模型，走火山方舟（Volcano Ark），复用同一个 ARK_API_KEY
    # 方舟新版支持直接用模型名调用（需在控制台开通），也可填 ep-xxx 接入点 ID
    "doubao": {
        "provider": "openai_compatible",
        "base_url": "https://ark.cn-beijing.volces.com/api/v3",
        "api_key_env": "ARK_API_KEY",
        "model_name": "doubao-seed-2-1-turbo-260628",  # 2.1 快速款，日常对话便宜快
    },
    "seed": {
        "provider": "openai_compatible",
        "base_url": "https://ark.cn-beijing.volces.com/api/v3",
        "api_key_env": "ARK_API_KEY",
        "model_name": "doubao-seed-2-1-pro-260628",  # Seed 旗舰：Coding/Agent/多模态
    },
    "qwen": {
        "provider": "openai_compatible",
        "base_url": "https://dashscope.aliyuncs.com/compatible-mode/v1",
        "api_key_env": "QWEN_API_KEY",
        "model_name": "qwen-plus",
    },
    "openai": {
        "provider": "openai_compatible",
        "base_url": "https://api.openai.com/v1",
        "api_key_env": "OPENAI_API_KEY",
        "model_name": "gpt-4o-mini",
    },
    "kimi": {
        "provider": "openai_compatible",
        "base_url": "https://api.moonshot.cn/v1",
        "api_key_env": "KIMI_API_KEY",
        "model_name": "kimi-k2.6",
        "fixed_temperature": 1,  # kimi-k2.6 only allows temperature=1
    },
    "glm": {
        "provider": "openai_compatible",
        "base_url": "https://open.bigmodel.cn/api/paas/v4",
        "api_key_env": "GLM_API_KEY",
        "model_name": "glm-4-flash",
    },
    "siliconflow": {
        "provider": "openai_compatible",
        "base_url": "https://api.siliconflow.cn/v1",
        "api_key_env": "SILICONFLOW_API_KEY",
        "model_name": "Qwen/Qwen2.5-7B-Instruct",  # 永久免费
    },
    "groq": {
        "provider": "openai_compatible",
        "base_url": "https://api.groq.com/openai/v1",
        "api_key_env": "GROQ_API_KEY",
        "model_name": "openai/gpt-oss-120b",  # OpenAI 开源模型，Groq 免费托管、超低延迟，推理/代码强
    },
    "ernie": {
        "provider": "openai_compatible",
        "base_url": "https://qianfan.baidubce.com/v2",
        "api_key_env": "ERNIE_API_KEY",  # 千帆控制台「API Key」页创建的 bce-v3 密钥，直接当 Bearer 用
        "model_name": "ernie-4.5-turbo-32k",  # ERNIE 4.5 Turbo
    },
    "minimax": {
        "provider": "openai_compatible",
        "base_url": "https://api.minimax.cn/v1",  # MiniMax 国内站 OpenAI 兼容接口
        "api_key_env": "MINIMAX_API_KEY",
        "model_name": "MiniMax-M3",  # 最新旗舰：1M 上下文、多模态、Coding/Agent 强
    },
    "openrouter": {
        "provider": "openai_compatible",
        "base_url": "https://openrouter.ai/api/v1",
        "api_key_env": "OPENROUTER_API_KEY",
        "model_name": "google/gemini-2.5-flash",  # Google Gemini 家族（直连 Gemini Key 不可用，走这里）；便宜快速，代码/多模态强
    },
    # 以下三个都走 OpenRouter（复用 OPENROUTER_API_KEY），是 OpenRouter 上独有的模型
    "nemotron": {
        "provider": "openai_compatible",
        "base_url": "https://openrouter.ai/api/v1",
        "api_key_env": "OPENROUTER_API_KEY",
        "model_name": "nvidia/nemotron-3-ultra-550b-a55b:free",  # 免费 550B 超大模型，1M 上下文
    },
    "r1": {
        "provider": "openai_compatible",
        "base_url": "https://openrouter.ai/api/v1",
        "api_key_env": "OPENROUTER_API_KEY",
        "model_name": "deepseek/deepseek-r1-0528",  # DeepSeek R1 推理模型，算法/数学难题
    },
    "nemotron_think": {
        "provider": "openai_compatible",
        "base_url": "https://openrouter.ai/api/v1",
        "api_key_env": "OPENROUTER_API_KEY",
        "model_name": "nvidia/nemotron-3-nano-omni-30b-a3b-reasoning:free",  # 免费推理模型，256k 上下文
    },
    # ── 非对话模型：文生图（与上面所有「文本进文本出」模型能力互补）──
    # 走火山方舟，复用 ARK_API_KEY；首次使用前需在方舟控制台「开通管理」开通
    "seedream": {
        "provider": "image_generation",
        "base_url": "https://ark.cn-beijing.volces.com/api/v3",
        "api_key_env": "ARK_API_KEY",
        "model_name": "doubao-seedream-5-0-260128",  # Seedream 5.0 文生图，尺寸支持 2K/3K/4K
    },
    "claude": {
        "provider": "anthropic",
        "api_key_env": "ANTHROPIC_API_KEY",
        "model_name": "claude-sonnet-4-20250514",
    },
    "gemini": {
        "provider": "google",
        "api_key_env": "GEMINI_API_KEY",
        "model_name": "gemini-2.0-flash",
    },
}


def generate_image(
    prompt: str,
    size: str = "2K",
    watermark: bool = False,
    save_path: str = None,
    model_alias: str = "seedream",
    timeout: int = 180,
) -> dict:
    """
    文生图（火山方舟 Seedream）。把文字描述变成图片，并自动下载到本地。

    Args:
        prompt: 画面描述，支持中英文，建议不超过 300 汉字，越具体越好
        size: 清晰度/尺寸，Seedream 5.0 支持 "2K" / "3K" / "4K"
        watermark: 是否添加「AI生成」水印，默认不加
        save_path: 图片保存路径；不传则自动存到 项目/outputs/images/ 下
        model_alias: 默认 "seedream"
        timeout: 超时秒数（高清图生成较慢，默认 180s）

    Returns:
        {"path": 本地文件路径, "url": 24小时临时链接,
         "size": 实际像素, "tokens": 本次消耗 token}
    """
    cfg = MODEL_CONFIG.get(model_alias)
    if not cfg or cfg.get("provider") != "image_generation":
        raise ValueError(f"'{model_alias}' 不是文生图模型别名")

    api_key = os.getenv(cfg["api_key_env"])
    if not api_key:
        raise ValueError(f"环境变量 {cfg['api_key_env']} 未设置，请检查 .env 文件")

    prompt = (prompt or "").strip()
    if not prompt:
        raise ValueError("画面描述（prompt）不能为空")

    endpoint = cfg["base_url"].rstrip("/") + "/images/generations"
    body = {
        "model": cfg["model_name"],
        "prompt": prompt,
        "size": size,
        "response_format": "url",       # 返回临时链接，下面立刻下载
        "watermark": bool(watermark),
    }
    req = urllib.request.Request(
        endpoint,
        data=json.dumps(body).encode("utf-8"),
        headers={
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
        },
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            data = json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        detail = e.read().decode("utf-8", errors="ignore")
        try:
            msg = json.loads(detail).get("error", {}).get("message", detail)
        except Exception:
            msg = detail
        hint = ""
        if e.code in (404, 403) or "开通" in str(msg) or "not found" in str(msg).lower():
            hint = (
                f"\n👉 若提示模型未开通/找不到：请登录火山方舟控制台「开通管理」页，"
                f"开通模型 {cfg['model_name']} 后重试（复用现有 ARK_API_KEY，无需换 Key）"
            )
        raise RuntimeError(f"图片生成失败（HTTP {e.code}）：{msg}{hint}") from None

    items = data.get("data") or []
    if not items or items[0].get("error"):
        err = items[0].get("error") if items else {"message": "返回结果为空"}
        raise RuntimeError(f"图片生成失败：{err}")

    img_url = items[0].get("url")
    actual_size = items[0].get("size", "")
    tokens = (data.get("usage") or {}).get("total_tokens", 0)
    if not img_url:
        raise RuntimeError("返回结果中没有图片链接")

    # 链接 24 小时失效，立即下载到本地。
    # 首选项目 outputs/images/；若目录不可写（权限受限环境）自动改存临时目录
    fname = time.strftime("seedream_%Y%m%d_%H%M%S.jpg")
    if save_path is None:
        preferred = os.path.join(
            os.path.dirname(os.path.abspath(__file__)), "outputs", "images"
        )
        fallback = os.path.join(tempfile.gettempdir(), "ai_workbench_images")
        for out_dir in (preferred, fallback):
            try:
                os.makedirs(out_dir, exist_ok=True)
                probe = os.path.join(out_dir, ".wtest")
                with open(probe, "w") as f:
                    f.write("ok")
                os.remove(probe)
                save_path = os.path.join(out_dir, fname)
                break
            except OSError:
                continue
        if save_path is None:
            raise RuntimeError("找不到可写的图片保存目录，请检查文件夹权限")
    else:
        os.makedirs(os.path.dirname(os.path.abspath(save_path)), exist_ok=True)

    urllib.request.urlretrieve(img_url, save_path)
    return {"path": save_path, "url": img_url, "size": actual_size, "tokens": tokens}


class LLMCaller:
    """大模型统一调用器"""

    def __init__(self, model_alias: str, model: str = None):
        """
        初始化指定模型的调用器。

        Args:
            model_alias: 模型别名，可选值见 MODEL_CONFIG 的 key：
                deepseek, doubao, qwen, openai, kimi, claude, gemini,
                glm, siliconflow, groq, ernie, openrouter
            model: 可选，临时指定具体模型名，覆盖该别名的默认模型。
                聚合平台（siliconflow/openrouter）一个 Key 可调多个模型，
                例如 LLMCaller("siliconflow", model="deepseek-ai/DeepSeek-V3.2")
                或   LLMCaller("openrouter", model="deepseek/deepseek-r1-0528")
        """
        if model_alias not in MODEL_CONFIG:
            raise ValueError(
                f"未知模型别名: {model_alias}，"
                f"支持: {list(MODEL_CONFIG.keys())}"
            )
        if MODEL_CONFIG[model_alias]["provider"] == "image_generation":
            raise ValueError(
                f"'{model_alias}' 是文生图模型，不能用 LLMCaller().chat() 聊天。"
                f"请改用 generate_image() 函数（from llm_caller import generate_image）"
            )

        self.alias = model_alias
        self.config = MODEL_CONFIG[model_alias]
        self.provider = self.config["provider"]

        # 获取 API Key
        self.api_key = os.getenv(self.config["api_key_env"])
        if not self.api_key:
            raise ValueError(
                f"环境变量 {self.config['api_key_env']} 未设置，"
                f"请检查 .env 文件"
            )

        # 获取模型名
        if "model_name_env" in self.config:
            self.model_name = os.getenv(self.config["model_name_env"])
            if not self.model_name:
                raise ValueError(
                    f"环境变量 {self.config['model_name_env']} 未设置"
                )
        else:
            self.model_name = self.config["model_name"]

        # 调用方临时指定模型名（聚合平台换模型用）
        if model:
            self.model_name = model

        # 初始化对应 SDK 的客户端（懒加载：只导入实际用到的那家 SDK）
        if self.provider == "openai_compatible":
            from openai import OpenAI
            self.client = OpenAI(
                api_key=self.api_key,
                base_url=self.config["base_url"],
            )
        elif self.provider == "anthropic":
            from anthropic import Anthropic
            self.client = Anthropic(api_key=self.api_key)
        elif self.provider == "google":
            import google.generativeai as genai
            genai.configure(api_key=self.api_key)
            self.client = genai.GenerativeModel(self.model_name)

    def chat(
        self,
        messages: list[dict],
        temperature: float = 0.7,
        max_tokens: int = 2048,
        strip_thoughts: bool = True,
        images: list[str] | None = None,
    ) -> str:
        """
        发送对话请求，返回模型回复文本。

        Args:
            messages: 对话消息列表，格式为
                [{"role": "user", "content": "你好"}, ...]
                支持 user/assistant/system 角色
            temperature: 温度参数，0=确定性，1=更随机
            max_tokens: 最大生成 token 数
            strip_thoughts: 是否自动去除回复中的 <think>…</think> 思考块，
                默认 True（思考型模型如 MiniMax-M3/R1 适用）；
                想看完整推理过程时传 False
            images: 可选，本地图片路径列表，会附加到最后一条 user 消息
                （仅视觉模型支持，如 qwen-plus / gemini / doubao-seed 等）

        Returns:
            模型回复的文本字符串
        """
        if images:
            messages = self._attach_images(messages, images)

        if self.provider == "openai_compatible":
            result = self._chat_openai(messages, temperature, max_tokens)
        elif self.provider == "anthropic":
            result = self._chat_anthropic(messages, temperature, max_tokens)
        elif self.provider == "google":
            result = self._chat_google(messages, temperature, max_tokens)
        else:
            raise ValueError(f"不支持的 provider: {self.provider}")

        if strip_thoughts:
            result = strip_thinking(result)
        return result

    def _attach_images(self, messages: list[dict], images: list[str]) -> list[dict]:
        """把图片附加到最后一条 user 消息上（OpenAI 多模态 content 格式）。"""
        messages = [dict(m) for m in messages]  # 浅拷贝，不改调用方的列表
        for i in range(len(messages) - 1, -1, -1):
            if messages[i]["role"] == "user":
                text = messages[i].get("content") or ""
                if isinstance(text, list):  # 已经是多模态格式
                    content = list(text)
                else:
                    content = [{"type": "text", "text": text}]
                for path in images:
                    content.append({
                        "type": "image_url",
                        "image_url": {"url": _image_data_url(path)},
                    })
                messages[i]["content"] = content
                return messages
        raise ValueError("带图片调用时 messages 中必须至少有一条 user 消息")

    def _chat_openai(self, messages, temperature, max_tokens):
        """OpenAI 兼容格式的调用（DeepSeek/豆包/千问/GPT/Kimi/GLM）"""
        # 某些模型（如 kimi-k2.6）只允许固定 temperature
        temp = self.config.get("fixed_temperature", temperature)
        response = self.client.chat.completions.create(
            model=self.model_name,
            messages=messages,
            temperature=temp,
            max_tokens=max_tokens,
        )
        return response.choices[0].message.content

    def _chat_anthropic(self, messages, temperature, max_tokens):
        """Anthropic Claude 的调用"""
        system_msg = ""
        chat_messages = []
        for msg in messages:
            if msg["role"] == "system":
                system_msg += msg["content"] + "\n"
            else:
                chat_messages.append(msg)

        kwargs = {
            "model": self.model_name,
            "max_tokens": max_tokens,
            "messages": chat_messages,
            "temperature": temperature,
        }
        if system_msg:
            kwargs["system"] = system_msg.strip()

        response = self.client.messages.create(**kwargs)
        return response.content[0].text

    def _chat_google(self, messages, temperature, max_tokens):
        """Google Gemini 的调用"""
        import google.generativeai as genai  # 懒加载
        system_instruction = None
        chat_messages = []
        for msg in messages:
            if msg["role"] == "system":
                system_instruction = msg["content"]
            elif msg["role"] == "user":
                chat_messages.append({"role": "user", "parts": [msg["content"]]})
            elif msg["role"] == "assistant":
                chat_messages.append(
                    {"role": "model", "parts": [msg["content"]]}
                )

        if system_instruction:
            self.client = genai.GenerativeModel(
                self.model_name,
                system_instruction=system_instruction,
            )

        gen_config = genai.types.GenerationConfig(
            temperature=temperature,
            max_output_tokens=max_tokens,
        )

        response = self.client.generate_content(
            chat_messages,
            generation_config=gen_config,
        )
        return response.text

    def chat_stream(self, messages: list[dict], **kwargs):
        """
        流式输出（逐字返回），适用于需要打字机效果的对话场景。

        Yields:
            每次返回一小段文本
        """
        if self.provider != "openai_compatible":
            yield self.chat(messages, **kwargs)
            return

        stream = self.client.chat.completions.create(
            model=self.model_name,
            messages=messages,
            stream=True,
            **kwargs,
        )
        for chunk in stream:
            if chunk.choices[0].delta.content:
                yield chunk.choices[0].delta.content


# ============================================================
# 快捷函数：一行代码调用
# ============================================================
def ask(model: str, prompt: str, system: str = None) -> str:
    """
    一行代码调用大模型。

    Args:
        model: 模型别名 (deepseek/doubao/qwen/openai/kimi/claude/gemini/glm)
        prompt: 你的问题
        system: 可选的系统提示词

    Returns:
        模型回复文本

    Example:
        from llm_caller import ask
        answer = ask("deepseek", "解释什么是快速排序")
        print(answer)
    """
    messages = []
    if system:
        messages.append({"role": "system", "content": system})
    messages.append({"role": "user", "content": prompt})

    caller = LLMCaller(model)
    return caller.chat(messages)


def ask_all(prompt: str, models: list[str] = None) -> dict:
    """
    同时向多个模型提问，返回各模型回复的字典。

    Args:
        prompt: 你的问题
        models: 要问的模型列表，默认全部

    Returns:
        {model_alias: reply_text}
    """
    if models is None:
        models = list(MODEL_CONFIG.keys())

    results = {}
    for m in models:
        try:
            results[m] = ask(m, prompt)
        except Exception as e:
            results[m] = f"[ERROR] {e}"
    return results


# ============================================================
# 入口：直接运行可测试
# ============================================================
if __name__ == "__main__":
    test_prompt = "请用一句话介绍你自己"
    print(f"测试问题: {test_prompt}\n{'='*60}")

    for model in MODEL_CONFIG:
        try:
            reply = ask(model, test_prompt)
            print(f"\n[{model}] 回复:\n{reply}")
        except Exception as e:
            print(f"\n[{model}] 失败: {e}")
