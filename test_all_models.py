"""
一键测试所有已配置模型的连通性。
运行：python test_all_models.py
"""

import time
from llm_caller import LLMCaller, MODEL_CONFIG


def test_model(alias: str) -> dict:
    """测试单个模型"""
    result = {"alias": alias, "success": False, "reply": "", "error": "", "latency": 0}
    try:
        start = time.time()
        caller = LLMCaller(alias)
        reply = caller.chat(
            [{"role": "user", "content": "请回复'连接成功'四个字"}],
            max_tokens=20,
        )
        result["latency"] = round(time.time() - start, 2)
        result["reply"] = reply
        result["success"] = True
    except Exception as e:
        result["error"] = str(e)
    return result


def main():
    import sys
    sys.stdout.reconfigure(encoding='utf-8')

    print("=" * 60)
    print("大模型 API 连通性测试")
    print("=" * 60)

    results = []
    for alias in MODEL_CONFIG:
        print(f"\n测试 [{alias}]...", end=" ", flush=True)
        r = test_model(alias)
        results.append(r)
        if r["success"]:
            print(f"成功 ({r['latency']}s) 回复: {r['reply'][:30]}")
        else:
            print(f"失败: {r['error'][:60]}")

    # 汇总
    print("\n" + "=" * 60)
    print("测试汇总:")
    success = sum(1 for r in results if r["success"])
    total = len(results)
    print(f"成功: {success}/{total}")

    if success < total:
        print("\n失败模型及原因:")
        for r in results:
            if not r["success"]:
                print(f"  - {r['alias']}: {r['error']}")

    print("\n提示: 失败的模型请检查 .env 中的 API Key 是否正确配置。")


if __name__ == "__main__":
    main()
