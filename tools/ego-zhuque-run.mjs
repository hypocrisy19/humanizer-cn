// 朱雀检测：填入一篇 C 版，提交，等待结果或验证码
import { readFile } from "node:fs/promises";

const ID = "01";
const FILE = `D:/iscc/humanizer/eval/out/${ID}_C.txt`;

const task = await taskSpace("zhuque-detect-20261029");
const page = task.page("p1");

const text = (await readFile(FILE, "utf8")).trim();
console.log("TEXT", ID, text.length, "chars");

// 确保处于输入态
const hasArea = await page.evaluate(() => !!document.querySelector(".el-textarea__inner"));
if (!hasArea) {
  await page.click("button.clear-btn", { label: "清空" });
  await page.waitForTimeout(800);
}

await page.fill(".el-textarea__inner", text);
await page.waitForTimeout(400);

const before = await page.evaluate(() => ({
  quota: Array.from(document.querySelectorAll("button")).map((b) => b.innerText).find((t) => t.includes("立即检测")),
  len: document.querySelector(".el-textarea__inner")?.value?.length,
}));
console.log("FILLED", JSON.stringify(before));

await page.click("button.submit-btn", { label: "立即检测" });

// 等结果或验证码
let state = "timeout";
for (let i = 0; i < 40; i += 1) {
  await page.waitForTimeout(1000);
  const s = await page.evaluate(() => {
    const alert = document.querySelector(".el-alert__description");
    const seg = document.querySelector(".txt-segment-box");
    const cap = document.querySelector("iframe[src*=captcha]");
    const capBox = cap ? cap.getBoundingClientRect() : null;
    const dialog = document.querySelector(".el-dialog__wrapper");
    const dialogVisible = dialog && dialog.offsetParent !== null;
    return {
      alert: alert ? alert.innerText.trim() : "",
      hasSeg: !!seg,
      segLen: seg ? (seg.innerText || "").length : 0,
      captchaVisible: !!(capBox && capBox.width > 10 && capBox.height > 10),
      dialogVisible,
      quota: Array.from(document.querySelectorAll("button")).map((b) => b.innerText).find((t) => t.includes("立即检测")),
      bodyPct: (document.body.innerText.match(/[\d.]+%/g) || []).slice(0, 8),
    };
  });
  if (s.captchaVisible || s.dialogVisible) { state = "captcha"; console.log("CAPTCHA", JSON.stringify(s)); break; }
  if (s.alert || s.hasSeg) { state = "result"; console.log("RESULT", JSON.stringify(s)); break; }
}
console.log("STATE", state);

const finalInfo = await page.evaluate(() => {
  const alert = document.querySelector(".el-alert__description");
  const body = document.body.innerText;
  return {
    verdict: alert ? alert.innerText.trim() : null,
    percent: (body.match(/[\d.]+%/g) || []).slice(0, 10),
    around: body.slice(0, 200),
    quota: Array.from(document.querySelectorAll("button")).map((b) => b.innerText).find((t) => t.includes("立即检测")),
  };
});
console.log("FINAL", JSON.stringify(finalInfo));