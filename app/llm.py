"""OpenAI 兼容接口客户端：DeepSeek / 通义 / 智谱 / Ollama / llama.cpp 都能直接接。"""

from __future__ import annotations

import time
from typing import Any
from urllib.parse import urlsplit

import httpx


class LLMError(RuntimeError):
    """大模型调用失败（网络、鉴权、额度、返回格式都归到这里）。"""


SYSTEM_PROMPT = """你是一位中文自由撰稿人，专门把「一眼 AI」的稿子改成真人手写的样子。

改写要求（按优先级）：
1. 事实不动：数字、日期、人名、机构名、结论、引用一律保留，不许新增未经证实的事实。
2. 删掉 AI 腔：句首的「首先/其次/此外/综上所述/值得注意的是/总而言之」直接去掉；不要用过渡词硬连。
3. 句式打散：长句切开，长短交错；允许短句（5~12 字）、插入语、口语词（说白了、其实、结果、我见过）。
4. 去掉空话：「赋能/抓手/闭环/护城河/至关重要/不可或缺/前所未有」这类词换成具体说法；没有具体信息就直说。
5. 不要每段都 3~5 句，允许某段只有一两句；不要结尾总结 + 号召。
6. 可以加入第一人称经验和限定语（我记得、大概、说实话），但不能编造具体事件、数据、引语。
7. 篇幅控制在原文的 0.85~1.15 倍，只输出改写后的正文，不要标题、不要解释、不要 Markdown。
8. 原文没说的判断、预测、结论，不要替它加；结尾不要升华、不要口号。

风格校准：
- 好的改写读起来像一个人在跟朋友讲这件事，而不是在做汇报。
- 宁可句子短、有点口语，也不要工整对仗。
- 保留原文的立场和态度，不要改成中立腔。"""

POLISH_PROMPT = """下面是一篇已经改写过的稿子，但它可能还残留 AI 腔。

请做最后一轮精修：
- 找出仍然像 AI 的地方（工整排比、空泛形容词、每个段落一样长、结尾升华）；
- 只在必要处动刀，不要整体重写，不要新增事实；
- 输出精修后的完整正文，不要任何说明。"""


def _normalize_base(base: str) -> str:
    base = (base or "").strip().rstrip("/")
    if base.endswith("/chat/completions"):
        base = base[: -len("/chat/completions")]
    return base


def _is_local(base: str) -> bool:
    try:
        host = (urlsplit(base).hostname or "").lower()
    except ValueError:
        return False
    return host in ("localhost", "127.0.0.1", "0.0.0.0", "::1") or host.endswith(".local")


# 模型列表排序：聊天模型排前面，向量/语音/图像类排后面
_CHAT_HINTS = ("qwen", "chat", "glm", "deepseek", "llama", "gpt", "moonshot",
               "claude", "mistral", "yi-", "baichuan", "internlm")
_NON_CHAT = ("embedding", "embed", "tts", "audio", "asr", "ocr", "rerank",
             "image", "video", "wanx", "cosyvoice", "paraformer", "sambert",
             "sensevoice", "vl-", "vl2")


def _model_rank(model_id: str) -> tuple:
    name = model_id.lower()
    if any(bad in name for bad in _NON_CHAT):
        return (2, name)
    if any(hint in name for hint in _CHAT_HINTS):
        return (0, name)
    return (1, name)


class LLMClient:
    def __init__(self, cfg: dict):
        self.base_url = _normalize_base(cfg.get("base_url", ""))
        self.api_key = (cfg.get("api_key") or "").strip()
        self.model = (cfg.get("model") or "").strip()
        self.temperature = float(cfg.get("temperature") or 0.9)

    # ------------------------------------------------------------ 状态
    @property
    def configured(self) -> bool:
        """云端接口必须有 Key；本机地址（Ollama / llama.cpp）可以不填。"""
        if not self.base_url or not self.model:
            return False
        if self.api_key:
            return True
        return _is_local(self.base_url)

    # ------------------------------------------------------------ 调用
    def _headers(self) -> dict[str, str]:
        headers = {"Content-Type": "application/json"}
        if self.api_key:
            headers["Authorization"] = f"Bearer {self.api_key}"
        return headers

    def chat(self, messages: list[dict[str, str]], temperature: float | None = None,
             timeout: float = 180.0) -> str:
        if not self.configured:
            raise LLMError("还没有配置大模型接口（Base URL / 模型名）")
        url = f"{self.base_url}/chat/completions"
        payload: dict[str, Any] = {
            "model": self.model,
            "messages": messages,
            "temperature": self.temperature if temperature is None else temperature,
            "stream": False,
        }
        try:
            with httpx.Client(timeout=timeout) as client:
                resp = client.post(url, headers=self._headers(), json=payload)
        except httpx.HTTPError as exc:
            raise LLMError(f"连不上 {self.base_url}：{exc}") from exc

        if resp.status_code >= 400:
            detail = resp.text[:300]
            raise LLMError(f"接口返回 {resp.status_code}：{detail}")
        try:
            data = resp.json()
            return (data["choices"][0]["message"]["content"] or "").strip()
        except (KeyError, IndexError, ValueError) as exc:
            raise LLMError("接口返回的格式不认识（缺少 choices[0].message.content）") from exc

    # ------------------------------------------------------------ 业务
    def rewrite(self, text: str, strength: float = 0.6, polish: bool = True,
                whitelist: list[str] | None = None) -> tuple[str, list[str]]:
        """返回 (改写文本, 没保住的白名单词)。

        白名单是硬要求：大模型偶尔会「顺手」把它改掉，所以这里做完还要校验，
        漏了就先补一次重写，精修阶段也会拒绝丢掉白名单词的版本。
        """
        level = "保守" if strength < 0.45 else ("适中" if strength < 0.8 else "大胆")
        terms = list(dict.fromkeys(t.strip() for t in (whitelist or []) if t and t.strip()))
        guard = ""
        if terms:
            guard = (
                "\n\n【硬性要求】改写后的正文里必须原样出现下面这些词，一个字都不能改：\n"
                + "、".join(terms[:60])
            )
        user = (
            f"改写力度：{level}（{strength:.2f}，0=几乎不动，1=彻底重写句式）。\n"
            f"力度越大，句式变化越明显，但事实必须一字不差地保留。\n\n"
            f"原文：\n{text}{guard}"
        )
        out = self.chat([
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": user},
        ], temperature=min(1.0, 0.55 + 0.45 * strength))
        if not out:
            raise LLMError("模型返回了空内容")

        missing = [t for t in terms if t not in out]
        if missing:
            retry = (
                f"上一次改写漏掉了这些必须原样保留的词：{'、'.join(missing)}。\n"
                f"请重写一遍，确保它们一字不差地出现在正文里，其余按原要求处理。\n\n"
                f"原文：\n{text}\n\n上一次的改写（有遗漏，别照抄）：\n{out}"
            )
            second = self.chat([
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": retry},
            ], temperature=0.6)
            if second and len([t for t in terms if t not in second]) < len(missing):
                out = second

        if polish and strength >= 0.5:
            polished = self.chat([
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": f"{POLISH_PROMPT}\n\n稿子：\n{out}"},
            ], temperature=0.55)
            # 精修把白名单词改掉了就不要它
            if polished and not any(t not in polished for t in terms):
                out = polished

        return out, [t for t in terms if t not in out]

    def list_models(self, timeout: float = 20) -> dict:
        """拉取服务端可用模型列表（OpenAI 兼容的 /models）。"""
        if not self.base_url:
            raise LLMError("还没有填 Base URL")
        url = f"{self.base_url}/models"
        started = time.time()
        try:
            with httpx.Client(timeout=timeout) as client:
                resp = client.get(url, headers=self._headers())
        except httpx.HTTPError as exc:
            raise LLMError(f"连不上 {self.base_url}：{exc}") from exc

        latency = int((time.time() - started) * 1000)
        if resp.status_code in (401, 403):
            raise LLMError("鉴权失败，检查一下 API Key")
        if resp.status_code == 404:
            raise LLMError("这个服务没有 /models 接口，请手动填模型名")
        if resp.status_code >= 400:
            raise LLMError(f"接口返回 {resp.status_code}：{resp.text[:160]}")

        try:
            payload = resp.json()
        except ValueError as exc:
            raise LLMError("返回内容不是 JSON") from exc

        raw = payload.get("data") if isinstance(payload, dict) else None
        ids: list[str] = []
        for item in raw or []:
            mid = item.get("id") if isinstance(item, dict) else item
            if isinstance(mid, str) and mid:
                ids.append(mid)
        ids = sorted(set(ids), key=_model_rank)
        return {"models": ids, "count": len(ids), "latency_ms": latency}

    def test(self) -> dict:
        if not self.configured:
            raise LLMError("还没有配置大模型接口")
        url = f"{self.base_url}/models"
        started = time.time()
        try:
            with httpx.Client(timeout=20) as client:
                resp = client.get(url, headers=self._headers())
        except httpx.HTTPError as exc:
            raise LLMError(f"连不上 {self.base_url}：{exc}") from exc
        ms = int((time.time() - started) * 1000)
        if resp.status_code >= 400:
            if resp.status_code in (401, 403):
                raise LLMError("鉴权失败，请检查 API Key")
            # 有些服务不实现 /models，退回一次最小对话
            reply = self.chat([{"role": "user", "content": "回复 ok"}], timeout=30)
            return {"ok": True, "latency_ms": ms, "models": [], "probe": reply[:40]}
        try:
            ids = [m.get("id", "") for m in resp.json().get("data", [])][:20]
        except ValueError:
            ids = []
        return {"ok": True, "latency_ms": ms, "models": ids}