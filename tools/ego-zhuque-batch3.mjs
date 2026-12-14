// 朱雀批量 v4：用「额度递减」判断检测完成，容忍页面卡顿
import { readFile, writeFile } from "node:fs/promises";

const TASKS = JSON.parse(await readFile("D:/iscc/humanizer/tools/.zhuque_tasks.json", "utf8"));
const OUT = "D:/iscc/humanizer/tools/.zhuque_results.json";
const WAIT_SECONDS = 260;
const MAX_CONSECUTIVE_FAIL = 2;

const task = await taskSpace("zhuque-detect-20261029");
const page = task.page("p1");

const readState = () => page.evaluate(() => {
  const seg = document.querySelector(".txt-segment-box");
  const alert = document.querySelector(".el-alert__description");
  const body = document.body.innerText || "";
  const btnText = Array.from(document.querySelectorAll("button"))
    .map((b) => (b.innerText || "").trim())
    .find((t) => t.includes("立即检测") || t.includes("检测中")) || "";
  const m = btnText.match(/剩余(\d+)次/);
  return {
    hasTextarea: !!document.querySelector(".el-textarea__inner"),
    alert: alert ? alert.innerText.trim() : "",
    segTotal: seg ? (seg.innerText || "").length : 0,
    segs: seg ? Array.from(seg.children).map((c) => ({
      cls: c.className.replace("txt-segmentType-", ""),
      len: (c.innerText || "").length,
    })) : [],
    btnText,
    quota: m ? Number(m[1]) : null,
    lenHint: body.includes("检测文本长度需大于"),
  };
});

async function readyForInput() {
  for (let attempt = 0; attempt < 5; attempt += 1) {
    const s = await readState();
    if (s.hasTextarea) return true;
    if (s.btnText.includes("检测中") || s.quota === null) {
      await page.waitForTimeout(6000);
      continue;
    }
    try {
      await page.click("button.clear-btn", { label: "清空" });
    } catch (_) { /* ignore */ }
    await page.waitForTimeout(1500);
  }
  return (await readState()).hasTextarea;
}

async function runOne(entry) {
  const text = (await readFile(`D:/iscc/humanizer/eval/out/${entry.id}_${entry.kind}.txt`, "utf8")).trim();
  if (text.length <= 350) return { ...entry, error: `太短 ${text.length}` };
  if (!(await readyForInput())) return { ...entry, error: "输入框不可用" };

  const before = await readState();
  await page.fill(".el-textarea__inner", text);
  await page.waitForTimeout(250);
  await page.click("button.submit-btn", { label: "立即检测" });

  for (let i = 0; i < WAIT_SECONDS; i += 1) {
    await page.waitForTimeout(1500);
    const s = await readState();
    if (s.lenHint) return { ...entry, error: "长度不足" };
    const quotaDropped = before.quota !== null && s.quota !== null && s.quota < before.quota;
    if (quotaDropped && s.alert && s.segTotal > 100) {
      return { ...entry, verdict: s.alert, segs: s.segs, quota: s.quota };
    }
  }
  const last = await readState();
  return { ...entry, error: "等待超时", partial: { alert: last.alert, quota: last.quota } };
}

let fails = 0;
for (const entry of TASKS) {
  console.log("RUN", entry.id, entry.kind);
  const r = await runOne(entry);
  console.log("RESULT", JSON.stringify(r));

  let rows = [];
  try { rows = JSON.parse(await readFile(OUT, "utf8")); } catch (_) { rows = []; }
  rows.push(r);
  await writeFile(OUT, JSON.stringify(rows, null, 2));

  fails = r.error ? fails + 1 : 0;
  if (fails >= MAX_CONSECUTIVE_FAIL) {
    console.log("ABORT 连续失败");
    break;
  }
  await page.waitForTimeout(1500);
}
console.log("DONE");