/*
 * C++ 调用大模型 API 示例
 * 支持 OpenAI 兼容格式的 6 个模型（DeepSeek/千问/GPT/Kimi/GLM/豆包）
 * 编译：mkdir build && cd build && cmake .. && cmake --build .
 * 运行：./ai_chat
 *
 * 环境变量设置（bash）：
 *   export DEEPSEEK_API_KEY="sk-你的key"
 *   export QWEN_API_KEY="sk-你的key"
 *   export KIMI_API_KEY="sk-你的key"
 *   export GLM_API_KEY="你的key"
 */

#include <iostream>
#include <string>
#include <map>
#include <vector>
#include <cstdlib>
#include <cpr/cpr.h>
#include <nlohmann/json.hpp>

using json = nlohmann::json;

// ============================================================
// 模型配置表
// ============================================================
struct ModelConfig {
    std::string name;
    std::string base_url;
    std::string api_key;
    std::string model;
};

// 从环境变量获取配置
ModelConfig get_config(const std::string& alias) {
    std::map<std::string, ModelConfig> configs = {
        {"deepseek", {
            "DeepSeek",
            "https://api.deepseek.com/chat/completions",
            std::getenv("DEEPSEEK_API_KEY") ? std::getenv("DEEPSEEK_API_KEY") : "",
            "deepseek-chat"
        }},
        {"qwen", {
            "通义千问",
            "https://dashscope.aliyuncs.com/compatible-mode/v1/chat/completions",
            std::getenv("QWEN_API_KEY") ? std::getenv("QWEN_API_KEY") : "",
            "qwen-plus"
        }},
        {"openai", {
            "OpenAI GPT",
            "https://api.openai.com/v1/chat/completions",
            std::getenv("OPENAI_API_KEY") ? std::getenv("OPENAI_API_KEY") : "",
            "gpt-4o-mini"
        }},
        {"kimi", {
            "Kimi",
            "https://api.moonshot.cn/v1/chat/completions",
            std::getenv("KIMI_API_KEY") ? std::getenv("KIMI_API_KEY") : "",
            "moonshot-v1-8k"
        }},
        {"glm", {
            "GLM",
            "https://open.bigmodel.cn/api/paas/v4/chat/completions",
            std::getenv("GLM_API_KEY") ? std::getenv("GLM_API_KEY") : "",
            "glm-4-flash"
        }},
        {"doubao", {
            "豆包",
            "https://ark.cn-beijing.volces.com/api/v3/chat/completions",
            std::getenv("DOUBAO_API_KEY") ? std::getenv("DOUBAO_API_KEY") : "",
            std::getenv("DOUBAO_ENDPOINT_ID") ? std::getenv("DOUBAO_ENDPOINT_ID") : ""
        }},
    };

    if (configs.find(alias) == configs.end()) {
        throw std::runtime_error("未知模型: " + alias);
    }
    return configs[alias];
}

// ============================================================
// 发送聊天请求（OpenAI 兼容格式）
// ============================================================
std::string chat(const std::string& alias, const std::string& prompt) {
    ModelConfig cfg = get_config(alias);

    if (cfg.api_key.empty()) {
        throw std::runtime_error("API Key 未设置，请检查环境变量");
    }

    // 构造请求 JSON
    json body = {
        {"model", cfg.model},
        {"messages", json::array({
            json{{"role", "user"}, {"content", prompt}}
        })},
        {"max_tokens", 2048},
        {"temperature", 0.7}
    };

    // 发送 HTTP POST 请求
    cpr::Response r = cpr::Post(
        cpr::Url{cfg.base_url},
        cpr::Header{
            {"Content-Type", "application/json"},
            {"Authorization", "Bearer " + cfg.api_key}
        },
        cpr::Body{body.dump()}
    );

    if (r.status_code != 200) {
        throw std::runtime_error(
            "API 请求失败 (HTTP " + std::to_string(r.status_code) + "): " + r.text
        );
    }

    // 解析响应
    json resp = json::parse(r.text);
    return resp["choices"][0]["message"]["content"].get<std::string>();
}

// ============================================================
// 主函数
// ============================================================
int main() {
    std::cout << "===== C++ 大模型 API 调用测试 =====" << std::endl;

    std::vector<std::string> models = {"deepseek", "qwen", "kimi", "glm"};
    std::string prompt = "请用一句话介绍什么是快速排序";

    for (const auto& m : models) {
        std::cout << "\n测试 [" << m << "]..." << std::endl;
        try {
            std::string reply = chat(m, prompt);
            std::cout << "回复: " << reply << std::endl;
        } catch (const std::exception& e) {
            std::cerr << "失败: " << e.what() << std::endl;
        }
    }

    // 交互式对话
    std::cout << "\n===== 交互式对话（输入 quit 退出，switch 切换模型）=====" << std::endl;
    std::string model = "deepseek";
    std::cout << "当前模型: " << model << std::endl;

    while (true) {
        std::cout << "\n你: ";
        std::string input;
        std::getline(std::cin, input);

        if (input == "quit") break;
        if (input == "switch") {
            std::cout << "可选: deepseek qwen kimi glm openai doubao" << std::endl;
            std::cout << "输入模型名: ";
            std::cin >> model;
            std::cin.ignore();
            std::cout << "已切换到: " << model << std::endl;
            continue;
        }
        if (input.empty()) continue;

        try {
            std::string reply = chat(model, input);
            std::cout << "AI: " << reply << std::endl;
        } catch (const std::exception& e) {
            std::cerr << "错误: " << e.what() << std::endl;
        }
    }

    return 0;
}
