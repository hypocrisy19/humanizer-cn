/* 人味工坊 · 前端逻辑（无框架、无构建） */
const $ = (sel) => document.querySelector(sel);
const $$ = (sel) => Array.from(document.querySelectorAll(sel));

const CIRC = 2 * Math.PI * 52; // 与 CSS 中 r=52 保持一致

const state = {
  result: null,
  busy: false,
  config: { llm_configured: false, model: "" },
  providers: null,
  modelList: [],
  localCandidates: {},
  batch: { files: [], rows: [], running: false },
};

const STORAGE_KEY = "humanizer:draft";

/* ------------------------------------------------------------ 工具 */

function toast(msg, isError = false) {
  const el = $("#toast");
  el.textContent = msg;
  el.classList.toggle("err", isError);
  el.hidden = false;
  requestAnimationFrame(() => el.classList.add("show"));
  clearTimeout(toast._t);
  toast._t = setTimeout(() => {
    el.classList.remove("show");
    setTimeout(() => { el.hidden = true; }, 220);
  }, 2600);
}

function setBusy(busy) {
  state.busy = busy;
  const btn = $("#btnRewrite");
  btn.disabled = busy;
  btn.querySelector(".spinner").hidden = !busy;
  btn.querySelector(".label").textContent = busy ? "改写中" : "开始改写";
}

function scoreTone(score) {
  if (score < 30) return "var(--good)";
  if (score < 60) return "var(--warn)";
  return "var(--bad)";
}

function paintRing(rootSel, score, levelText) {
  const root = $(rootSel);
  const bar = root.querySelector(".bar");
  const value = root.querySelector(".ring-value");
  const pct = Math.max(0, Math.min(100, score));
  bar.style.strokeDasharray = String(CIRC);
  bar.style.strokeDashoffset = String(CIRC * (1 - pct / 100));
  bar.style.stroke = scoreTone(pct);
  value.textContent = String(score);
  const meta = root.parentElement.querySelector(".score-level");
  if (levelText && meta) meta.textContent = levelText;
}

function resetRings() {
  ["#ringBefore", "#ringAfter"].forEach((sel) => {
    const root = $(sel);
    const bar = root.querySelector(".bar");
    bar.style.strokeDashoffset = String(CIRC);
    bar.style.stroke = "var(--accent)";
    root.querySelector(".ring-value").textContent = "--";
  });
  $("#levelBefore").textContent = "等待分析";
  $("#levelAfter").textContent = "等待分析";
  $("#deltaBox").hidden = true;
}

/* ------------------------------------------------------------ 输入区 */

function updateInputMeta() {
  const text = $("#input").value;
  $("#charCount").textContent = `${text.replace(/\s/g, "").length} 字`;
  const paras = text.split(/\n\s*\n|\n/).filter((p) => p.trim()).length;
  $("#paraCount").textContent = `${paras} 段`;
}

function persistDraft() {
  try {
    localStorage.setItem(STORAGE_KEY, JSON.stringify({
      text: $("#input").value,
      engine: $("#engine").value,
      strength: $("#strength").value,
    }));
  } catch (_) { /* 隐私模式下忽略 */ }
}

function restoreDraft() {
  try {
    const raw = localStorage.getItem(STORAGE_KEY);
    if (!raw) return;
    const data = JSON.parse(raw);
    if (data.text) $("#input").value = data.text;
    if (data.engine) $("#engine").value = data.engine;
    if (data.strength) {
      $("#strength").value = data.strength;
      updateStrengthLabel();
    }
  } catch (_) { /* ignore */ }
}

function updateStrengthLabel() {
  const v = Number($("#strength").value);
  $("#strengthLabel").textContent = v < 30 ? "轻" : v < 70 ? "适中" : "重";
}

const ENGINE_HINTS = {
  rule: "规则引擎完全离线，先做「去套话、去空话、拆长句」这一步。不会编造内容。",
  local: "本地 12B 人味模型：每版约 2 分钟，跑完按朱雀分数挑最好的一版。需先启动 llama-server。",
  hybrid: "先让大模型重写一遍，再用规则清掉残留的机器腔。需要先在设置里配置接口。",
  llm: "完全交给大模型改写，句式变化最大。需要先在设置里配置 OpenAI 兼容接口。",
};

function isLocal() {
  return $("#engine").value === "local";
}

function updateEngineHint() {
  $("#engineHint").textContent = ENGINE_HINTS[$("#engine").value] || "";
  $("#localNField").hidden = !isLocal();
  // 本地改写走固定提示词，不读「力度」，隐藏掉避免误导
  $("#strengthField").hidden = isLocal();
  updateBadge();
}

function updateBadge() {
  const badge = $("#llmBadge");
  if (isLocal()) {
    badge.classList.remove("on");
    badge.textContent = "本地 12B";
    badge.title = "使用本地 12B 模型改写，需先启动 llama-server";
    return;
  }
  const ok = Boolean(state.config && state.config.llm_configured);
  badge.classList.toggle("on", ok);
  badge.textContent = ok ? `大模型 · ${(state.config && state.config.model) || "已配置"}` : "仅规则引擎";
  badge.title = ok
    ? `已连接：${state.config.base_url}`
    : "大模型未配置，仅能用规则引擎";
}

/* ------------------------------------------------------------ 结果区 */

function resetResult() {
  state.result = null;
  state.localCandidates = {};
  resetRings();
  $("#resultText").textContent = "";
  $("#resultText").hidden = true;
  $("#emptyResult").hidden = false;
  $("#featureList").innerHTML = '<div class="empty small"><p>还没有分析结果</p></div>';
  $("#diffList").innerHTML = '<div class="empty small"><p>改写之后会显示逐段对照</p></div>';
  $("#candidateList").innerHTML =
    '<div class="empty small"><p>选「本地 12B」并点改写，这里会出现每一版的分数</p></div>';
  $("#localProgress").textContent = "";
  $("#localProgress").dataset.base = "";
  $("#notes").textContent = "";
  $("#btnCopy").disabled = true;
  $("#btnReuse").disabled = true;
  $("#btnDownload").disabled = true;
  showPane("result");
}

function showPane(name) {
  $$(".tab").forEach((t) => t.classList.toggle("active", t.dataset.tab === name));
  $$(".pane").forEach((p) => p.classList.toggle("active", p.id === `pane-${name}`));
}

function renderResult(res) {
  state.result = res;

  paintRing("#ringBefore", res.before.score, res.before.level.label);
  paintRing("#ringAfter", res.after.score, res.after.level.label);

  const delta = res.before.score - res.after.score;
  $("#deltaBox").hidden = false;
  $("#deltaValue").textContent = (delta > 0 ? "−" : delta < 0 ? "+" : "±") + Math.abs(delta);
  const tone = delta > 0 ? "var(--good)" : delta < 0 ? "var(--bad)" : "var(--muted)";
  $("#deltaValue").style.color = tone;
  $("#deltaBox").style.borderColor = delta > 0 ? "rgba(52,211,153,.28)" : "rgba(251,113,133,.28)";
  $("#deltaBox").style.background = delta > 0 ? "rgba(52,211,153,.10)" : "rgba(251,113,133,.10)";

  const resultEl = $("#resultText");
  resultEl.textContent = res.text;
  resultEl.hidden = false;
  $("#emptyResult").hidden = true;

  renderDiff(res.diff);
  renderReport(res);

  $("#btnCopy").disabled = false;
  $("#btnReuse").disabled = false;
  $("#btnDownload").disabled = false;

  const bits = [...(res.notes || []), ...(res.applied_labels || [])];
  const engine = res.engine_label || "";
  const when = res.created_at ? `历史 · ${fmtTime(res.created_at)} · ` : "";
  $("#notes").textContent = `${when}${engine} · ${fmtElapsed(res.elapsed_ms)}`
    + (bits.length ? ` · ${bits.join(" · ")}` : "");

  if (historyVisible()) refreshHistory();
}

function renderDiff(blocks) {
  const list = $("#diffList");
  if (!blocks || !blocks.length) {
    list.innerHTML = '<div class="empty small"><p>没有可对照的段落</p></div>';
    return;
  }
  list.innerHTML = blocks.map((b) => {
    if (b.type === "ins") {
      return `<div class="diff-block"><div class="diff-cell tag" data-tag="原文">（新增段落）</div>
        <div class="diff-cell tag" data-tag="改写">${b.new}</div></div>`;
    }
    if (b.type === "del") {
      return `<div class="diff-block"><div class="diff-cell tag" data-tag="原文">${b.orig}</div>
        <div class="diff-cell tag" data-tag="改写">（整段删除）</div></div>`;
    }
    return `<div class="diff-block">
      <div class="diff-cell tag" data-tag="原文">${b.orig}</div>
      <div class="diff-cell tag" data-tag="改写">${b.new}</div>
    </div>`;
  }).join("");
}

function renderReport(res) {
  const list = $("#featureList");
  const beforeMap = {};
  (res.before.features || []).forEach((f) => { beforeMap[f.id] = f; });
  const feats = res.after.features || [];
  if (!feats.length) {
    list.innerHTML = '<div class="empty small"><p>还没有分析结果</p></div>';
    return;
  }
  list.innerHTML = feats.map((f) => {
    const old = beforeMap[f.id];
    const delta = old ? f.score - old.score : 0;
    const deltaHtml = old
      ? `<span class="muted" style="font-size:12px;margin-left:8px">${delta > 0 ? "↑" : delta < 0 ? "↓" : "="}${Math.abs(delta)}</span>`
      : "";
    const ev = (f.evidence || []).slice(0, 4)
      .map((e) => `<span>${escapeHtml(e)}</span>`).join("");
    return `<div class="feature">
      <div class="feature-top">
        <span class="feature-name">${escapeHtml(f.label)}</span>
        ${deltaHtml}
        <span class="feature-score" style="color:${scoreTone(f.score)}">${f.score}</span>
      </div>
      <div class="feature-detail">${escapeHtml(f.detail)}</div>
      <div class="bar-track"><div class="bar-fill" style="width:${f.score}%;background:${scoreTone(f.score)}"></div></div>
      ${ev ? `<div class="evidence">${ev}</div>` : ""}
    </div>`;
  }).join("");
}

function escapeHtml(str) {
  return String(str)
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;");
}

/* ------------------------------------------------------------ 历史记录 */

function fmtElapsed(ms) {
  const n = Number(ms || 0);
  if (!n) return "—";
  return n < 1000 ? `${n}ms` : `${(n / 1000).toFixed(1)}s`;
}

function fmtTime(iso) {
  try {
    const d = new Date(iso);
    const p = (n) => String(n).padStart(2, "0");
    return `${p(d.getMonth() + 1)}-${p(d.getDate())} ${p(d.getHours())}:${p(d.getMinutes())}`;
  } catch (_) {
    return iso || "";
  }
}

function historyVisible() {
  return !$("#historyDrawer").hidden;
}

async function openHistory() {
  const mask = $("#drawerMask");
  const drawer = $("#historyDrawer");
  mask.hidden = false;
  drawer.hidden = false;
  void drawer.offsetWidth; // 强制回流，保证 transition 从关闭状态开始（后台标签页 rAF 可能不跑）
  mask.classList.add("show");
  drawer.classList.add("open");
  await refreshHistory();
}

function closeHistory() {
  const mask = $("#drawerMask");
  const drawer = $("#historyDrawer");
  if (drawer.hidden) return;
  drawer.classList.remove("open");
  mask.classList.remove("show");
  setTimeout(() => {
    drawer.hidden = true;
    mask.hidden = true;
  }, 260);
}

async function refreshHistory() {
  try {
    const resp = await fetch("/api/history?limit=50");
    if (!resp.ok) throw new Error("加载失败");
    renderHistoryList(await resp.json());
  } catch (_) {
    $("#historyList").innerHTML = '<div class="empty small"><p>历史加载失败</p></div>';
  }
}

function renderHistoryList(data) {
  const items = data.items || [];
  $("#historyCount").textContent = `${data.total || 0} 条`;
  if (!items.length) {
    $("#historyList").innerHTML =
      '<div class="empty small"><p>还没有记录</p><p class="empty-sub">每次改写都会自动存一条</p></div>';
    return;
  }
  $("#historyList").innerHTML = items.map((it) => `
    <div class="history-item" data-id="${it.id}">
      <div class="history-meta">
        <span>${fmtTime(it.created_at)}</span>
        <span class="history-tag">${escapeHtml(it.engine_label)}</span>
        <span class="history-scores">${it.before_score} → ${it.after_score}</span>
        <button class="history-del" data-del="${it.id}" title="删除">✕</button>
      </div>
      <div class="history-preview">${escapeHtml((it.preview || "").replace(/…+$/, ""))}…</div>
    </div>`).join("");
}

async function loadHistoryRecord(id) {
  try {
    const resp = await fetch(`/api/history/${id}`);
    if (!resp.ok) throw new Error("记录不存在");
    const data = await resp.json();
    renderResult(data);
    showPane("result");
    closeHistory();
    toast("已打开历史记录");
  } catch (err) {
    toast(err.message, true);
  }
}

async function deleteHistory(id) {
  if (!window.confirm("删除这条历史记录？")) return;
  await fetch(`/api/history/${id}`, { method: "DELETE" });
  await refreshHistory();
  toast("已删除");
}

async function clearHistory() {
  if (!window.confirm("清空全部历史记录？此操作不可撤销。")) return;
  await fetch("/api/history", { method: "DELETE" });
  await refreshHistory();
  toast("历史已清空");
}

function onHistoryClick(e) {
  const del = e.target.closest("[data-del]");
  if (del) {
    e.stopPropagation();
    deleteHistory(Number(del.dataset.del));
    return;
  }
  const item = e.target.closest(".history-item");
  if (item) loadHistoryRecord(Number(item.dataset.id));
}

function reuseOriginal() {
  if (!state.result) return;
  $("#input").value = state.result.original || "";
  updateInputMeta();
  persistDraft();
  $("#input").focus();
  toast("已放回输入框，可重新改写");
}

/* ------------------------------------------------------------ 本地 12B */

function labelText(label) {
  return { 0: "人工", 1: "AI", 2: "疑似" }[label] ?? "—";
}

function labelClass(label) {
  if (label === 0) return "";
  if (label === 2) return "warn";
  if (label === 1) return "bad";
  return "";
}

function fmtScore(score) {
  return score === null || score === undefined ? "—" : Number(score).toFixed(4);
}

function candNotes(c) {
  const bits = [];
  if (c.missing && c.missing.length) bits.push(`缺事实：${c.missing.join("、")}`);
  if (c.negation) bits.push(`否定词 ${c.negation.before}→${c.negation.after}`);
  if (c.flags && c.flags.length) bits.push(`风格：${c.flags.join("、")}`);
  return bits.join(" · ") || "事实完整，无风格提示";
}

function renderCandidate(c, best) {
  const tone = c.score == null ? "var(--muted)" : scoreTone(c.score * 100);
  const card = document.createElement("div");
  card.className = "cand-card" + (best ? " best" : "");
  card.dataset.idx = String(c.index);
  card.innerHTML = `
    <div class="cand-head">
      <span class="cand-title">第 ${c.index} 版</span>
      <span class="cand-tag ${labelClass(c.label)}">${labelText(c.label)}</span>
      <span>${c.chars} 字 · ${c.seconds}s</span>
      <span class="cand-score" style="color:${tone}">${fmtScore(c.score)}</span>
    </div>
    <div class="cand-preview">${escapeHtml(c.text.slice(0, 140))}${c.text.length > 140 ? "…" : ""}</div>
    <div class="cand-actions">
      <button class="btn ghost small" data-use="${c.index}">用这一版</button>
      <span class="cand-note">${escapeHtml(candNotes(c))}</span>
    </div>`;
  return card;
}

async function doLocalRewrite() {
  const text = $("#input").value.trim();
  if (!text) { toast("先粘一段文本进来", true); return; }
  if (state.busy) return;

  const n = Number($("#localN").value || 2);
  setBusy(true);
  showPane("candidates");

  state.localCandidates = {};
  const list = $("#candidateList");
  list.innerHTML = "";
  const started = Date.now();
  const progress = $("#localProgress");
  const segs = Math.max(1, Math.ceil(text.length / 800));
  const tick = setInterval(() => {
    const s = Math.floor((Date.now() - started) / 1000);
    progress.textContent = `${progress.dataset.base || "生成中"} · 已等待 ${s}s`;
  }, 1000);
  progress.dataset.base = segs > 1
    ? `长文分 ${segs} 段改写，共生成 ${n} 个版本…`
    : `正在生成 ${n} 个版本…`;
  progress.textContent = progress.dataset.base;

  try {
    const beforeRes = await fetch("/api/analyze", {
      method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ text }),
    }).then((r) => r.json()).catch(() => null);
    if (beforeRes) paintRing("#ringBefore", beforeRes.score, beforeRes.level.label);

    const resp = await fetch("/api/local/stream", {
      method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ text, n }),
    });
    if (!resp.ok) {
      const data = await resp.json().catch(() => ({}));
      throw new Error(data.detail || `请求失败（${resp.status}）`);
    }

    const reader = resp.body.getReader();
    const decoder = new TextDecoder("utf-8");
    let buf = "";
    let got = 0;
    for (;;) {
      const { done, value } = await reader.read();
      if (done) break;
      buf += decoder.decode(value, { stream: true });
      let pos;
      while ((pos = buf.indexOf("\n\n")) >= 0) {
        const raw = buf.slice(0, pos).trim();
        buf = buf.slice(pos + 2);
        if (!raw.startsWith("data: ")) continue;
        let evt;
        try { evt = JSON.parse(raw.slice(6)); } catch (_) { continue; }

        if (evt.type === "candidate") {
          got += 1;
          state.localCandidates[evt.index] = evt;
          list.appendChild(renderCandidate(evt, false));
          progress.dataset.base = `已完成 ${got}/${n} 版`;
        } else if (evt.type === "error") {
          const div = document.createElement("div");
          div.className = "cand-card";
          div.innerHTML = `<div class="cand-head"><span class="cand-title">第 ${evt.index} 版</span>
            <span class="cand-tag bad">失败</span></div>
            <div class="cand-preview">${escapeHtml(evt.message || "")}</div>`;
          list.appendChild(div);
        } else if (evt.type === "done") {
          if (evt.best) {
            const card = list.querySelector(`.cand-card[data-idx="${evt.best}"]`);
            if (card) card.classList.add("best");
            progress.dataset.base = `完成：${evt.count} 版，最佳是第 ${evt.best} 版`;
          } else {
            progress.dataset.base = "没有生成出有效版本";
          }
        }
      }
    }
  } catch (err) {
    progress.dataset.base = "";
    progress.textContent = "";
    toast(err.message || "本地改写失败", true);
  } finally {
    clearInterval(tick);
    setBusy(false);
  }
}

async function useCandidate(idx) {
  const c = state.localCandidates && state.localCandidates[idx];
  if (!c) return;
  const analysis = await fetch("/api/analyze", {
    method: "POST", headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ text: c.text }),
  }).then((r) => r.json()).catch(() => null);

  if (analysis) paintRing("#ringAfter", analysis.score, analysis.level.label);
  $("#resultText").textContent = c.text;
  $("#resultText").hidden = false;
  $("#emptyResult").hidden = true;
  $("#btnCopy").disabled = false;
  $("#btnReuse").disabled = false;
  $("#btnDownload").disabled = false;
  state.result = { text: c.text, original: $("#input").value.trim() };
  $("#notes").textContent = `本地 12B · 朱雀 ${fmtScore(c.score)} · ${c.seconds}s`
    + (c.missing && c.missing.length ? ` · 缺事实：${c.missing.join("、")}` : "");
  showPane("result");

  try {
    const saved = await fetch("/api/local/save", {
      method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        original: $("#input").value.trim(),
        text: c.text,
        score: c.score,
        seconds: c.seconds,
        index: idx,
      }),
    }).then((r) => r.json());
    if (saved && saved.ok) {
      toast(`已采用第 ${idx} 版，并存入历史`);
      if (historyVisible()) refreshHistory();
      return;
    }
  } catch (_) { /* 存历史失败不影响采用 */ }
  toast(`已采用第 ${idx} 版`);
}

/* ------------------------------------------------------------ 动作 */

async function doRewrite() {
  const text = $("#input").value.trim();
  if (!text) {
    toast("先粘一段文本进来", true);
    return;
  }
  if (state.busy) return;

  setBusy(true);
  showPane("result");
  try {
    const resp = await fetch("/api/rewrite", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        text,
        engine: $("#engine").value,
        strength: Number($("#strength").value) / 100,
      }),
    });
    const data = await resp.json().catch(() => ({}));
    if (!resp.ok) throw new Error(data.detail || `请求失败（${resp.status}）`);
    renderResult(data);
    if (data.notes && data.notes.some((n) => n.includes("回退"))) {
      toast(data.notes[0], true);
    }
  } catch (err) {
    toast(err.message || "改写失败", true);
  } finally {
    setBusy(false);
  }
}

async function copyResult() {
  if (!state.result) return;
  try {
    await navigator.clipboard.writeText(state.result.text);
    toast("已复制到剪贴板");
  } catch (_) {
    toast("复制失败，请手动选中", true);
  }
}

function downloadResult() {
  if (!state.result) return;
  const blob = new Blob([state.result.text], { type: "text/plain;charset=utf-8" });
  const a = document.createElement("a");
  a.href = URL.createObjectURL(blob);
  a.download = "humanized.txt";
  a.click();
  URL.revokeObjectURL(a.href);
}

async function loadSample() {
  try {
    const resp = await fetch("/api/sample");
    const data = await resp.json();
    if (data.text) {
      $("#input").value = data.text;
      updateInputMeta();
      persistDraft();
      toast("已填入一段 AI 味很重的示例");
    }
  } catch (_) {
    toast("示例加载失败", true);
  }
}

/* ------------------------------------------------------------ 设置 */

async function loadProviders() {
  if (state.providers) return state.providers;
  const data = await fetch("/api/providers").then((r) => r.json()).catch(() => ({ items: [] }));
  state.providers = data.items || [];
  const sel = $("#cfgPreset");
  sel.innerHTML = '<option value="">选择后自动填 Base URL 与模型</option>'
    + state.providers.map((p) => `<option value="${p.id}">${escapeHtml(p.name)}</option>`).join("");
  return state.providers;
}

function applyPreset() {
  const p = (state.providers || []).find((x) => x.id === $("#cfgPreset").value);
  state.modelList = [];
  hideModelDropdown();
  if (!p) {
    $("#cfgPresetNote").textContent = "";
    $("#cfgModelHint").textContent = "";
    return;
  }
  $("#cfgBaseUrl").value = p.base_url;
  $("#cfgModel").value = p.model;
  $("#cfgPresetNote").textContent = p.note || "";
  $("#cfgModelHint").textContent = "已填默认模型，可点「拉取模型」换";
}

/* -------- 模型下拉（自绘，不用 datalist：有值时浏览器会过滤成空） -------- */

function showModelDropdown(filter) {
  const list = state.modelList || [];
  if (!list.length) return;
  const q = (filter || "").trim().toLowerCase();
  const items = q ? list.filter((m) => m.toLowerCase().includes(q)) : list;
  const box = $("#modelDropdown");
  if (!items.length) {
    box.hidden = true;
    return;
  }
  box.innerHTML = items.slice(0, 500).map((m) =>
    `<div class="model-option" data-model="${escapeHtml(m)}" title="${escapeHtml(m)}">${escapeHtml(m)}</div>`
  ).join("");
  box.hidden = false;
}

function hideModelDropdown() {
  const box = $("#modelDropdown");
  if (!box) return;
  box.hidden = true;
  box.innerHTML = "";
}

function pickModel(name) {
  $("#cfgModel").value = name;
  hideModelDropdown();
  $("#cfgModelHint").textContent = `已选 ${name}`;
}

async function fetchModels(quiet = false) {
  const hint = $("#cfgModelHint");
  if (!quiet) hint.textContent = "拉取中…";
  try {
    const resp = await fetch("/api/models", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        base_url: $("#cfgBaseUrl").value.trim(),
        api_key: $("#cfgApiKey").value.trim(),
      }),
    });
    const data = await resp.json().catch(() => ({}));
    if (!resp.ok) throw new Error(data.detail || "拉取失败");
    state.modelList = data.models || [];
    hint.textContent = state.modelList.length
      ? `共 ${state.modelList.length} 个可选 · ${data.latency_ms}ms · 点输入框展开`
      : "接口没返回模型，手动填吧";
    if (state.modelList.length && !quiet) showModelDropdown("");
    return state.modelList;
  } catch (err) {
    state.modelList = [];
    hint.textContent = quiet ? "" : err.message;
    return [];
  }
}

async function openSettings() {
  const [cfg] = await Promise.all([
    fetch("/api/config").then((r) => r.json()).catch(() => ({})),
    loadProviders(),
  ]);
  $("#cfgBaseUrl").value = cfg.base_url || "";
  $("#cfgModel").value = cfg.model || "";
  $("#cfgApiKey").value = "";
  $("#cfgKeyHint").textContent = cfg.api_key_set ? `已保存 ${cfg.api_key_hint}` : "未保存";
  $("#cfgWhitelist").value = (cfg.whitelist || []).join("\n");
  $("#cfgPolish").checked = cfg.polish !== false;
  $("#cfgClearKey").checked = false;

  const cur = (cfg.base_url || "").toLowerCase();
  const match = (state.providers || []).find((p) => p.base_url && p.base_url.toLowerCase() === cur);
  $("#cfgPreset").value = match ? match.id : "";
  $("#cfgPresetNote").textContent = match ? match.note : "";

  $("#testResult").textContent = "";
  $("#testResult").className = "test-result";
  state.modelList = [];
  hideModelDropdown();
  $("#settings").showModal();

  // 已经存过 Key 的话，静默拉一次模型列表，打开下拉就能选
  if (cfg.api_key_set) fetchModels(true);
}

async function saveSettings() {
  const payload = {
    base_url: $("#cfgBaseUrl").value.trim(),
    model: $("#cfgModel").value.trim(),
    api_key: $("#cfgApiKey").value.trim(),
    clear_key: $("#cfgClearKey").checked,
    polish: $("#cfgPolish").checked,
    whitelist: $("#cfgWhitelist").value
      .split("\n")
      .map((line) => line.trim())
      .filter(Boolean),
  };
  try {
    const resp = await fetch("/api/config", {
      method: "PUT",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
    if (!resp.ok) throw new Error("保存失败");
    const cfg = await resp.json();
    applyConfig(cfg);
    hideModelDropdown();
    $("#settings").close();
    toast(cfg.base_url && cfg.model ? "设置已保存" : "已清除大模型配置");
  } catch (err) {
    toast(err.message, true);
  }
}

async function testSettings() {
  const el = $("#testResult");
  el.textContent = "测试中…";
  el.className = "test-result";
  try {
    const resp = await fetch("/api/config/test", { method: "POST" });
    const data = await resp.json().catch(() => ({}));
    if (!resp.ok) throw new Error(data.detail || "连接失败");
    el.textContent = `连接成功 · ${data.latency_ms}ms` + (data.models?.length ? ` · ${data.models.length} 个模型` : "");
    el.className = "test-result ok";
  } catch (err) {
    el.textContent = err.message;
    el.className = "test-result err";
  }
}

function applyConfig(cfg) {
  state.config = cfg;
  updateBadge();
}

/* ------------------------------------------------------------ 批量 */

const BATCH_MAX = 60;

function openBatch() {
  $("#batchDialog").showModal();
}

function closeBatch() {
  if (!state.batch.running) $("#batchDialog").close();
}

function addBatchFiles(fileList) {
  const picked = Array.from(fileList).filter((f) => /\.(md|txt)$/i.test(f.name));
  if (!picked.length) { toast("没找到 .md / .txt 文件", true); return; }
  const room = BATCH_MAX - state.batch.files.length;
  if (room <= 0) { toast(`一次最多 ${BATCH_MAX} 个文件`, true); return; }

  Promise.all(picked.slice(0, room).map(async (f) => ({ name: f.name, text: await f.text() })))
    .then((items) => {
      state.batch.files.push(...items);
      renderBatchFiles();
      toast(`已加入 ${items.length} 个文件`);
      if (picked.length > room) toast(`超出上限，只收了前 ${room} 个`, true);
    });
}

async function walkEntry(entry, out) {
  if (entry.isFile) {
    out.push(await new Promise((res, rej) => entry.file(res, rej)));
  } else if (entry.isDirectory) {
    const reader = entry.createReader();
    let batch = [];
    do {
      batch = await new Promise((res, rej) => reader.readEntries(res, rej));
      for (const e of batch) await walkEntry(e, out);
    } while (batch.length);
  }
}

async function filesFromDrop(dt) {
  const entries = [];
  for (const item of dt.items) {
    const entry = item.webkitGetAsEntry && item.webkitGetAsEntry();
    if (entry) entries.push(entry);
  }
  if (!entries.length) return Array.from(dt.files || []);
  const out = [];
  for (const entry of entries) await walkEntry(entry, out);
  return out;
}

function renderBatchFiles() {
  const box = $("#batchFiles");
  const btn = $("#btnBatchStart");
  box.innerHTML = state.batch.files.map((f, i) => `
    <div class="batch-file">
      <span>${escapeHtml(f.name)}</span>
      <span class="size">${f.text.length} 字</span>
      ${state.batch.running ? "" : `<button class="history-del" data-rm="${i}" title="移除">✕</button>`}
    </div>`).join("");
  btn.disabled = !state.batch.files.length || state.batch.running;
  btn.textContent = state.batch.running
    ? "处理中…"
    : (state.batch.files.length ? `开始处理（${state.batch.files.length} 篇）` : "开始处理");
}

function batchRowHtml(r) {
  const label = r.error ? "失败" : (r.passed ? "通过" : "未通过");
  const score = r.score === null || r.score === undefined ? "—" : Number(r.score).toFixed(4);
  const st = r.error ? r.error : `${label} · 朱雀 ${score}`;
  return `<span class="name">${escapeHtml(r.name)}</span>
    <span class="st">${escapeHtml(st)}</span>`;
}

function handleBatchEvent(evt) {
  const box = $("#batchProgress");
  if (evt.type === "start") {
    box.innerHTML = "";
    state.batch.rows = [];
    return;
  }
  if (evt.type === "file_start") {
    const el = document.createElement("div");
    el.className = "batch-row";
    el.dataset.idx = String(evt.index);
    el.innerHTML = `<span class="name">${escapeHtml(evt.name)}</span>
      <span class="st">处理中… ${evt.chars} 字</span>`;
    box.appendChild(el);
    return;
  }
  if (evt.type === "file") {
    state.batch.rows.push(evt);
    const el = box.querySelector(`.batch-row[data-idx="${evt.index}"]`);
    if (el) {
      el.className = "batch-row " + (evt.error ? "bad" : (evt.passed ? "ok" : ""));
      el.innerHTML = batchRowHtml(evt);
    }
    return;
  }
  if (evt.type === "done") {
    renderBatchSummary(evt);
  }
}

function renderBatchSummary(evt) {
  const rows = state.batch.rows;
  const ok = rows.filter((r) => r.passed).length;
  const table = rows.map((r) => {
    if (r.error) {
      return `<tr><td>${escapeHtml(r.name)}</td><td>—</td><td>—</td><td>—</td>
        <td>失败：${escapeHtml(r.error)}</td></tr>`;
    }
    return `<tr>
      <td>${escapeHtml(r.name)}</td>
      <td>${r.chars}</td>
      <td>${fmtScore(r.base)}</td>
      <td>${fmtScore(r.score)}</td>
      <td>${r.passed ? "✅ 通过" : "❌ 未通过"}</td>
    </tr>`;
  }).join("");

  $("#batchSummary").innerHTML = `
    <div class="report-head" style="padding-bottom:6px">
      <span>共 ${evt.total} 篇，通过 ${ok} 篇</span>
      <button class="btn ghost small" id="btnBatchCsv">下载 CSV</button>
    </div>
    <table>
      <thead><tr><th>文件</th><th>字数</th><th>原文分</th><th>最佳分</th><th>结论</th></tr></thead>
      <tbody>${table}</tbody>
    </table>`;
  const btn = $("#btnBatchCsv");
  if (btn) btn.addEventListener("click", downloadBatchCsv);
}

function csvCell(value) {
  return `"${String(value ?? "").replace(/"/g, '""')}"`;
}

function downloadBatchCsv() {
  const header = ["文件", "字数", "原文分", "最佳分", "判定", "结论", "缺失事实", "风格提示"];
  const lines = [header.join(",")];
  for (const r of state.batch.rows) {
    if (r.error) {
      lines.push([csvCell(r.name), "", "", "", "", "失败", csvCell(r.error), ""].join(","));
      continue;
    }
    lines.push([
      csvCell(r.name), r.chars, fmtScore(r.base), fmtScore(r.score),
      csvCell(labelText(r.label)), r.passed ? "通过" : "未通过",
      csvCell((r.missing || []).join("、")), csvCell((r.flags || []).join("、")),
    ].join(","));
  }
  const blob = new Blob(["\ufeff" + lines.join("\n")], { type: "text/csv;charset=utf-8" });
  const a = document.createElement("a");
  a.href = URL.createObjectURL(blob);
  a.download = "batch-summary.csv";
  a.click();
  URL.revokeObjectURL(a.href);
}

async function startBatch() {
  if (!state.batch.files.length || state.batch.running) return;
  state.batch.running = true;
  state.batch.rows = [];
  $("#batchSummary").innerHTML = "";
  $("#batchProgress").innerHTML = "";
  renderBatchFiles();

  try {
    const resp = await fetch("/api/batch/stream", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        files: state.batch.files,
        n: Number($("#batchN").value || 2),
      }),
    });
    if (!resp.ok) {
      const data = await resp.json().catch(() => ({}));
      throw new Error(data.detail || `请求失败（${resp.status}）`);
    }
    const reader = resp.body.getReader();
    const decoder = new TextDecoder("utf-8");
    let buf = "";
    for (;;) {
      const { done, value } = await reader.read();
      if (done) break;
      buf += decoder.decode(value, { stream: true });
      let pos;
      while ((pos = buf.indexOf("\n\n")) >= 0) {
        const raw = buf.slice(0, pos).trim();
        buf = buf.slice(pos + 2);
        if (!raw.startsWith("data: ")) continue;
        let evt;
        try { evt = JSON.parse(raw.slice(6)); } catch (_) { continue; }
        handleBatchEvent(evt);
      }
    }
  } catch (err) {
    toast(err.message || "批量处理失败", true);
  } finally {
    state.batch.running = false;
    renderBatchFiles();
  }
}

/* ------------------------------------------------------------ 初始化 */

function bind() {
  $("#input").addEventListener("input", () => { updateInputMeta(); persistDraft(); });
  $("#engine").addEventListener("change", () => { updateEngineHint(); persistDraft(); });
  $("#localN").addEventListener("change", persistDraft);
  $("#strength").addEventListener("input", () => { updateStrengthLabel(); persistDraft(); });

  $("#btnRewrite").addEventListener("click", () => (isLocal() ? doLocalRewrite() : doRewrite()));
  $("#btnSample").addEventListener("click", loadSample);
  $("#btnClear").addEventListener("click", () => {
    $("#input").value = "";
    updateInputMeta();
    persistDraft();
    resetResult();
    $("#input").focus();
  });
  $("#btnCopy").addEventListener("click", copyResult);
  $("#btnReuse").addEventListener("click", reuseOriginal);
  $("#btnDownload").addEventListener("click", downloadResult);

  $("#btnHistory").addEventListener("click", openHistory);
  $("#btnCloseHistory").addEventListener("click", closeHistory);
  $("#drawerMask").addEventListener("click", closeHistory);
  $("#btnClearHistory").addEventListener("click", clearHistory);
  $("#historyList").addEventListener("click", onHistoryClick);
  $("#candidateList").addEventListener("click", (e) => {
    const btn = e.target.closest("[data-use]");
    if (btn) useCandidate(Number(btn.dataset.use));
  });

  $$(".tab").forEach((t) => t.addEventListener("click", () => showPane(t.dataset.tab)));

  $("#btnSettings").addEventListener("click", openSettings);

  // 批量
  $("#btnBatch").addEventListener("click", openBatch);
  $("#btnBatchClose").addEventListener("click", closeBatch);
  $("#btnPickFolder").addEventListener("click", () => $("#folderInput").click());
  $("#btnPickFiles").addEventListener("click", () => $("#filesInput").click());
  $("#folderInput").addEventListener("change", (e) => { addBatchFiles(e.target.files); e.target.value = ""; });
  $("#filesInput").addEventListener("change", (e) => { addBatchFiles(e.target.files); e.target.value = ""; });
  $("#btnBatchStart").addEventListener("click", startBatch);
  $("#batchFiles").addEventListener("click", (e) => {
    const btn = e.target.closest("[data-rm]");
    if (!btn) return;
    state.batch.files.splice(Number(btn.dataset.rm), 1);
    renderBatchFiles();
  });
  const dz = $("#dropZone");
  ["dragenter", "dragover"].forEach((name) => dz.addEventListener(name, (e) => {
    e.preventDefault();
    dz.classList.add("drag");
  }));
  ["dragleave", "drop"].forEach((name) => dz.addEventListener(name, (e) => {
    e.preventDefault();
    dz.classList.remove("drag");
  }));
  dz.addEventListener("drop", async (e) => {
    const files = await filesFromDrop(e.dataTransfer);
    addBatchFiles(files);
  });
  $("#cfgPreset").addEventListener("change", applyPreset);
  $("#btnFetchModels").addEventListener("click", () => fetchModels(false));
  $("#btnSave").addEventListener("click", saveSettings);
  $("#btnTest").addEventListener("click", testSettings);
  $("#btnCancel").addEventListener("click", () => { hideModelDropdown(); $("#settings").close(); });

  // 模型下拉：焦点/点击都展开全量（不按当前值过滤），输入时才过滤
  $("#cfgModel").addEventListener("focus", () => showModelDropdown(""));
  $("#cfgModel").addEventListener("click", (e) => { e.stopPropagation(); showModelDropdown(""); });
  $("#cfgModel").addEventListener("input", () => showModelDropdown($("#cfgModel").value));
  $("#cfgModel").addEventListener("keydown", (e) => {
    if (e.key === "Escape") { hideModelDropdown(); return; }
    if (e.key === "Enter" && !$("#modelDropdown").hidden) {
      const first = $("#modelDropdown .model-option");
      if (first) { e.preventDefault(); pickModel(first.dataset.model); }
    }
  });
  $("#modelDropdown").addEventListener("mousedown", (e) => {
    const opt = e.target.closest(".model-option");
    if (!opt) return;
    e.preventDefault();
    pickModel(opt.dataset.model);
  });
  document.addEventListener("click", (e) => {
    if (e.target.id === "cfgModel") return;
    if (e.target.closest("#modelDropdown")) return;
    hideModelDropdown();
  });

  document.addEventListener("keydown", (e) => {
    if ((e.ctrlKey || e.metaKey) && e.key === "Enter") {
      e.preventDefault();
      if (isLocal()) doLocalRewrite(); else doRewrite();
    }
    if (e.key === "Escape") closeHistory();
  });
}

async function init() {
  bind();
  restoreDraft();
  updateInputMeta();
  updateStrengthLabel();
  updateEngineHint();
  resetRings();

  const health = await fetch("/api/health").then((r) => r.json()).catch(() => null);
  if (health) {
    const cfg = await fetch("/api/config").then((r) => r.json()).catch(() => ({}));
    applyConfig(cfg);
  }
}

init();