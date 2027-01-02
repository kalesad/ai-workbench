"""本地网页入口：原创模型陈列工作台。沿用 llm_caller.py 的模型配置及调用。"""
import os
import re
import time
import webbrowser
import threading
from pathlib import Path
from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from llm_caller import LLMCaller, MODEL_CONFIG, generate_image

ROOT = Path(__file__).resolve().parent
AVAILABLE_ALIASES = ["deepseek","doubao","qwen","seed","minimax","kimi","glm","ernie","groq","openrouter","r1","nemotron","nemotron_think"]
THINKING_ALIASES = {"minimax","seed","doubao","r1","nemotron","nemotron_think","groq"}
VISION_ALIASES = {"deepseek","qwen","doubao","seed","minimax","kimi","openrouter"}
app = FastAPI(title="AI 工作台", docs_url=None, redoc_url=None)
app.mount("/web", StaticFiles(directory=ROOT / "web"), name="web")
# Only explicitly generated images within this process are served.
generated = {}

@app.get("/")
def index():
    return FileResponse(ROOT / "web/index.html")

@app.get("/api/models")
def models():
    return [{"id": alias, "model": MODEL_CONFIG[alias]["model_name"],
             "vision": alias in VISION_ALIASES,
             "configured": bool(os.getenv(MODEL_CONFIG[alias]["api_key_env"]))}
            for alias in AVAILABLE_ALIASES]

class ChatRequest(BaseModel):
    model: str
    prompt: str = Field(default="", max_length=200000)
    history: list[dict] = Field(default_factory=list, max_length=100)
    images: list[str] = Field(default_factory=list, max_length=4)
    show_thinking: bool = False

def safe_images(images):
    for image in images:
        if len(image)>16_000_000 or not re.fullmatch(r"data:image/(?:png|jpeg|webp|gif);base64,[A-Za-z0-9+/=]+", image):
            raise HTTPException(400, "图片格式不支持或文件过大")
    return [{"type":"image_url","image_url":{"url":x}} for x in images]

def history_messages(history, vision):
    result = []
    for msg in history:
        if msg.get("role") not in ("user","assistant") or not isinstance(msg.get("content"),str):
            raise HTTPException(400, "历史消息格式错误")
        content = msg["content"][:200000]
        images = msg.get("images") or []
        if images and vision and msg["role"]=="user":
            if not isinstance(images,list) or len(images)>4: raise HTTPException(400,"历史图片格式错误")
            content = [{"type":"text","text":content}] + safe_images(images)
        result.append({"role":msg["role"],"content":content})
    return result

@app.post("/api/chat")
def chat(req: ChatRequest):
    if req.model not in AVAILABLE_ALIASES:
        raise HTTPException(400, "未知模型")
    if not req.prompt.strip() and not req.images:
        raise HTTPException(400,"请输入问题或添加图片")
    if req.images and req.model not in VISION_ALIASES:
        raise HTTPException(400,"该模型不支持图片输入")
    messages=history_messages(req.history,req.model in VISION_ALIASES)
    content=req.prompt.strip() or "请分析这张图片并回答。"
    if req.images:
        content=[{"type":"text","text":content}]+safe_images(req.images)
    messages.append({"role":"user","content":content})
    start=time.monotonic()
    try:
        answer=LLMCaller(req.model).chat(messages,max_tokens=4096 if req.model in THINKING_ALIASES else 1024,strip_thoughts=not req.show_thinking)
        return {"answer":(answer or "").strip() or "模型返回为空，请重试。","seconds":round(time.monotonic()-start,1)}
    except Exception as e:
        # Never return configured keys or upstream request metadata to the browser.
        detail=str(e)
        for config in MODEL_CONFIG.values():
            key=os.getenv(config["api_key_env"])
            if key: detail=detail.replace(key,"[已隐藏]")
        raise HTTPException(502, f"调用失败：{detail[:1200]}") from None

class ImageRequest(BaseModel):
    prompt: str = Field(min_length=1,max_length=10000)
    size: str = "2K"
    watermark: bool = False

@app.post("/api/image")
def image(req: ImageRequest):
    if req.size not in {"2K","3K","4K"}: raise HTTPException(400,"请选择 2K、3K 或 4K")
    try:
        import uuid
        r=generate_image(req.prompt, size=req.size, watermark=req.watermark)
        token=uuid.uuid4().hex
        generated[token]=Path(r["path"]).resolve()
        return {"url":"/api/image/"+token,"size":r["size"],"tokens":r["tokens"],"filename":generated[token].name}
    except Exception as e:
        detail=str(e)
        key=os.getenv("ARK_API_KEY")
        if key: detail=detail.replace(key,"[已隐藏]")
        raise HTTPException(502,detail[:1200]) from None

@app.get("/api/image/{token}")
def get_image(token: str):
    path=generated.get(token)
    if path and path.is_file(): return FileResponse(path,media_type="image/jpeg")
    raise HTTPException(404,"图片不存在")

if __name__ == "__main__":
    import uvicorn
    if not os.getenv("WORKBENCH_NO_BROWSER"):
        threading.Timer(1.2,lambda:webbrowser.open("http://127.0.0.1:7860")).start()
    uvicorn.run(app,host="127.0.0.1",port=7860)
