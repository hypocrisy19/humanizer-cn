// 朱雀批量 v3：按分段字长判断新结果，避免「判定文案都一样」导致误判
import { readFile, writeFile } from "node:fs/promises";

const TASKS = JSON.parse(await readFile("D:/iscc/humanizer/tools/.zhuque_tasks.json", "utf8"));
const OUT = "D:/iscc/humanizer/tools/.zhuque_results.json";
const WAIT_SECONDS = 100;
const MAX_CONSECUTIVE_FAIL = 2;

const task = await taskSpace("zhuque-detect-20261029");
const page = task.page("p1");

async function ensureTextarea() {
  const has = await page.evaluate(() => !!document.querySelector(".el-textarea__inner"));
  if (has) return true;
  try {
    await page.click("button.clear-btn", { label: "清空" });
  } catch (_) { /* ignore */ }
  await page.waitForTimeout(900);
  return page.evaluate(() => !!document.querySelector(".el-textarea__inner"));
}

async function runOne(entry) {
  const text = (await readFile(`D:/iscc/humanizer/eval/out/${entry.id}_${entry.kind}.txt`, "utf8")).trim();
  if (text.length <= 350) return { ...entry, error: `太短 ${text.length}` };
  if (!(await ensureTextarea())) return { ...entry, error: "找不到输入框" };

  await page.fill(".el-textarea__inner", text);
  await page.waitForTimeout(250);
  await page.click("button.submit-btn", { label: "立即检测" });

  const target = text.length;
  for (let i = 0; i < WAIT_SECONDS; i += 1) {
    await page.waitForTimeout(1000);
    const s = await page.evaluate((expected) => {
      const seg = document.querySelector(".txt-segment-box");
      const alert = document.querySelector(".el-alert__description");
      const total = seg ? (seg.innerText || "").length : 0;
      const body = document.body.innerText || "";
      return {
        total,
        matched: !!seg && !!alert && Math.abs(total - expected) <= 4,
        alert: alert ? alert.innerText.trim() : "",
        segs: seg ? Array.from(seg.children).map((c) => ({
          cls: c.className.replace("txt-segmentType-", ""),
          len: (c.innerText || "").length,
        })) : [],
        lenHint: body.includes("检测文本长度需大于"),
        quota: (Array.from(document.querySelectorAll("button")).map((b) => b.innerText)
          .find((t) => t.includes("立即检测")) || ""),
      };
    }, target);

    if (s.lenHint) return { ...entry, error: "长度不足" };
    if (s.matched) {
      return { ...entry, verdict: s.alert, segs: s.segs, quota: s.quota };
    }
  }
  return { ...entry, error: "等待超时" };
}

let fails = 0;
for (const entry of TASKS) {
  console.log("RUN", entry.id, entry.kind);
  const r = await runOne(entry);
  console.log("RESULT", JSON.stringify(r));

  let rows = [];
  try {
    rows = JSON.parse(await readFile(OUT, "utf8"));
  } catch (_) { rows = []; }
  rows.push(r);
  await writeFile(OUT, JSON.stringify(rows, null, 2));

  fails = r.error ? fails + 1 : 0;
  if (fails >= MAX_CONSECUTIVE_FAIL) {
    console.log("ABORT 连续失败");
    break;
  }
  await page.waitForTimeout(1800);
}
console.log("DONE");