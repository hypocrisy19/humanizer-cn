"""常见大模型服务商的 OpenAI 兼容预设。

只做「填表」用：选中后把 Base URL 和模型名填进设置，用户仍然要自己贴 Key。
"""

from __future__ import annotations

PROVIDERS = [
    {
        "id": "qwen",
        "name": "通义千问 · 阿里云百炼",
        "base_url": "https://dashscope.aliyuncs.com/compatible-mode/v1",
        "model": "qwen-plus",
        "note": "兼容模式；模型可换 qwen-turbo / qwen-max / qwen2.5-72b-instruct",
    },
    {
        "id": "deepseek",
        "name": "DeepSeek",
        "base_url": "https://api.deepseek.com/v1",
        "model": "deepseek-chat",
        "note": "便宜，中文改写质量稳",
    },
    {
        "id": "zhipu",
        "name": "智谱 GLM",
        "base_url": "https://open.bigmodel.cn/api/paas/v4",
        "model": "glm-4-flash",
        "note": "flash 有免费额度",
    },
    {
        "id": "moonshot",
        "name": "Kimi · 月之暗面",
        "base_url": "https://api.moonshot.cn/v1",
        "model": "moonshot-v1-8k",
        "note": "",
    },
    {
        "id": "ollama",
        "name": "Ollama（本地）",
        "base_url": "http://127.0.0.1:11434/v1",
        "model": "qwen2.5:3b",
        "note": "本机跑，不用 Key",
    },
    {
        "id": "custom",
        "name": "自定义（任意 OpenAI 兼容接口）",
        "base_url": "",
        "model": "",
        "note": "填平台文档里的 Base URL，通常以 /v1 结尾",
    },
]