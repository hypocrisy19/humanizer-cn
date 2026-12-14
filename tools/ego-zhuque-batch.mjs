// 朱雀批量检测：按 tools/.zhuque_ids.json 里的编号，逐个提交 C 版并记录结果
import { readFile, writeFile } from "node:fs/promises";

const IDS = JSON.parse(await readFile("D:/iscc/humanizer/tools/.zhuque_ids.json", "utf8"));
const OUT = "D:/iscc/humanizer/tools/.zhuque_results.json";

const task = await taskSpace("zhuque-detect-20261029");
const page = task.page("p1");

const results = [];

async function ensureTextarea() {
  const has = await page.evaluate(() => !!document.querySelector(".el-textarea__inner"));
  if (has) return true;
  try {
    await page.click("button.clear-btn", { label: "清空" });
    await page.waitForTimeout(700);
  } catch (_) { /* 可能没有清空按钮 */ }
  return page.evaluate(() => !!document.querySelector(".el-textarea__inner"));
}

async function detect(id) {
  const file = `D:/iscc/humanizer/eval/out/${id}_C.txt`;
  const text = (await readFile(file, "utf8")).trim();
  if (text.length <= 350) return { id, error: `太短 ${text.length}` };

  if (!(await ensureTextarea())) return { id, error: "找不到输入框" };

  await page.fill(".el-textarea__inner", text);
  await page.waitForTimeout(300);
  await page.click("button.submit-btn", { label: "立即检测" });

  for (let i = 0; i < 45; i += 1) {
    await page.waitForTimeout(1000);
    const s = await page.evaluate(() => {
      const alert = document.querySelector(".el-alert__description");
      const seg = document.querySelector(".txt-segment-box");
      const card = document.querySelector(".card-right");
      const body = document.body.innerText || "";
      const cap = document.querySelector("iframe[src*=captcha]");
      const capRect = cap ? cap.getBoundingClientRect() : null;
      return {
        alert: alert ? alert.innerText.trim() : "",
        hasSeg: !!seg,
        cardText: card ? card.innerText.replace(/\s+/g, " ").slice(0, 300) : "",
        pct: (card ? card.innerText.match(/[\d.]+%/g) || [] : []),
        capShown: !!(capRect && capRect.width > 50 && capRect.height > 50),
        lenHint: body.includes("检测文本长度需大于"),
        quota: (Array.from(document.querySelectorAll("button")).map((b) => b.innerText).find((t) => t.includes("立即检测")) || ""),
      };
    });

    if (s.capShown) return { id, error: "captcha", raw: s };
    if (s.alert && !s.lenHint) {
      return { id, verdict: s.alert, cardText: s.cardText, pct: s.pct, quota: s.quota };
    }
    if (s.lenHint) return { id, error: "长度不足", quota: s.quota };
  }
  return { id, error: "超时" };
}

for (const id of IDS) {
  console.log("RUN", id, "...");
  const r = await detect(id);
  console.log("RESULT", JSON.stringify(r));
  results.push(r);
  await page.waitForTimeout(2500);
}

await writeFile(OUT, JSON.stringify(results, null, 2));
console.log("SAVED", OUT);