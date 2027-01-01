"""
命令行交互式对话工具，支持随时切换模型。
运行：python chat_cli.py
"""

import sys
from llm_caller import LLMCaller, MODEL_CONFIG

# 实测可用的别名（openai/gemini/claude/siliconflow 暂不可用，不列出）
AVAILABLE_ALIASES = [
    "deepseek", "qwen", "doubao", "seed", "minimax", "kimi", "glm",
    "ernie", "groq", "openrouter", "r1", "nemotron", "nemotron_think",
]


def main():
    sys.stdout.reconfigure(encoding='utf-8')

    print("=" * 60)
    print("AI 对话工具（命令行版）")
    print("=" * 60)

    # 列出可用模型
    print("\n可用模型:")
    for i, alias in enumerate(AVAILABLE_ALIASES, 1):
        cfg = MODEL_CONFIG[alias]
        model_display = cfg.get('model_name', cfg.get('model_name_env', ''))
        print(f"  {i}. {alias} - {model_display}")

    # 选择模型
    while True:
        choice = input("\n选择模型编号（回车默认 deepseek）: ").strip()
        if not choice:
            choice = "1"
        try:
            idx = int(choice) - 1
            alias = AVAILABLE_ALIASES[idx]
            break
        except (ValueError, IndexError):
            print("输入无效，请重试")

    # 初始化调用器
    try:
        caller = LLMCaller(alias)
        print(f"\n已切换到 [{alias}]，输入 'quit' 退出，'switch' 切换模型\n")
    except Exception as e:
        print(f"初始化失败: {e}")
        return

    # 对话循环
    messages = []
    while True:
        user_input = input("\n你: ").strip()
        if not user_input:
            continue
        if user_input.lower() == "quit":
            print("再见！")
            break
        if user_input.lower() == "switch":
            for i, a in enumerate(AVAILABLE_ALIASES, 1):
                print(f"  {i}. {a}")
            choice = input("选择模型编号: ").strip()
            try:
                idx = int(choice) - 1
                alias = AVAILABLE_ALIASES[idx]
                caller = LLMCaller(alias)
                messages = []
                print(f"\n已切换到 [{alias}]，上下文已清空")
            except Exception as e:
                print(f"切换失败: {e}")
            continue

        messages.append({"role": "user", "content": user_input})
        try:
            reply = caller.chat(messages)
            print(f"\nAI: {reply}")
            messages.append({"role": "assistant", "content": reply})
        except Exception as e:
            print(f"\n调用失败: {e}")


if __name__ == "__main__":
    main()
