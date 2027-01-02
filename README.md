# AI 工作台 · 思维陈列室
本地多模型 AI 工作台的原创前端重设计。原始模型配置及 SDK 调用封装 `llm_caller.py`、命令行程序和 C++ 示例保留。网页改用 FastAPI 轻量接口与原生 HTML/CSS/JS，旧 Gradio 页面不再使用。

> 使用前必读：本仓库不包含任何 API Key，下载后不能开箱直接调用模型。拿去使用时必须自己接入所用平台的 API Key（并自行承担对应调用费用），否则所有模型请求都会失败。

## 配置自己的 API Key
1. 在项目根目录把 `.env.template` 复制为 `.env`。
2. 打开 `.env`，按你要用的模型填写对应平台的 Key（例如 `DEEPSEEK_API_KEY=` 后填入你自己的 Key）；用不到的平台可以留空。各平台的 Key 需自行到对应开放平台申请。
3. 如果你是从旧版工作台迁移，直接把旧目录里的 `.env` 复制到新目录即可复用原有 Key，不必重新申请。
4. `.env` 已在 `.gitignore` 中忽略，请勿把含 Key 的文件提交或分享出去，密钥只保存在本机。

## 启动（Windows）
1. 解压至独立目录，将旧工作台的 **.env** 复制到新目录。安全起见，新压缩包不包含原有密钥或虚拟环境；不需要重新申请已有 Key。
2. 双击 `启动AI工作台.bat`，首次会安装 Python 依赖。需要已安装 Python 3.10+（建议 3.11/3.12）并能访问 Python 包源。
3. 浏览器访问 http://127.0.0.1:7860/ 。关闭命令行窗口即停止服务。

也可以手动运行（Windows / macOS / Linux）：
```bash
python -m venv .venv
# Windows: .venv\Scripts\activate
# macOS/Linux: source .venv/bin/activate
python -m pip install -r requirements.txt
python chat_web.py
```
如果没有原来的 .env，将 .env.template 复制为 .env，填写所用平台的 Key。

## 操作
- 单模型：点击陈列架上的品牌图标、箭头、刻度，或展开全部模型；识别图标始终与模型名称相邻。发送后按模型维持独立多轮上下文。
- 多模型协作：点击图标或模型目录可添加/移除模型，选中的模型带勾；一次发送并行请求，答案并排呈现，不限于原有四个槽位。可能产生多笔 API 用量。
- 专家会诊：先点击初答、审查、裁判角色区域，再选择对应模型；先初答，审查并行，最终裁判综合。
- AI 画图：复用原 Seedream 文生图，支持 2K/3K/4K、水印设置、结果预览和下载。
- 图片：上传、拖入或粘贴，最多四张；不支持视觉的模型显示跳过提示。
- Enter 发送，Shift+Enter 换行。图片、模型结果与上下文不持久化到浏览器；新会话会清除本次页面会话。生成图仍保存原项目 outputs/images/。
- 用户提供的参考作品仅作为视觉构图参考。模型品牌 Logo 来自 LobeHub Icons（MIT 代码许可；商标归各权利方所有），豆包使用官方公开头像，仅作本地模型识别。详见 web/assets/brands/SOURCES.md。同一品牌模型共用标识，名称区分版本。
- 只监听本机 127.0.0.1，不提供公开部署。模型请求会发送至你所选模型供应商；请勿提供不应公开的信息。
- 项目无需前端联网 CDN，不需要 Node 构建。可按原有方式修改 llm_caller.py 的 MODEL_CONFIG。
