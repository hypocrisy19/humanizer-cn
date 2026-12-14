// 读取朱雀当前页面的检测结果（验证码通过后运行）
import { readFile, writeFile } from "node:fs/promises";

const OUT = "D:/iscc/humanizer/tools/.zhuque_results.json";
const task = await taskSpace("zhuque-detect-20261029");
const page = task.page("p1");

await page.waitForTimeout(1500);

const info = await page.evaluate(() => {
  const alert = document.querySelector(".el-alert__description");
  const card = document.querySelector(".card-right");
  const seg = document.querySelector(".txt-segment-box");
  const txt = card ? card.innerText.replace(/\s+/g, " ") : "";
  return {
    verdict: alert ? alert.innerText.trim() : "",
    cardText: txt.slice(0, 400),
    pct: card ? (card.innerText.match(/[\d.]+%/g) || []) : [],
    hasSegment: !!seg,
    quotaText: (Array.from(document.querySelectorAll("button")).map((b) => b.innerText).find((t) => t.includes("立即检测")) || ""),
  };
});

console.log("READ", JSON.stringify(info, null, 2));

let rows = [];
try {
  rows = JSON.parse(await readFile(OUT, "utf8"));
} catch (_) {
  rows = [];
}
rows.push({ readAt: new Date().toISOString(), ...info });
await writeFile(OUT, JSON.stringify(rows, null, 2));
console.log("SAVED", OUT);