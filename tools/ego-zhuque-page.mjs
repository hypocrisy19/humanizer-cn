// 页面整体状态：URL、标题、关键元素、额度
const task = await taskSpace("zhuque-detect-20261029");
const page = task.page("p1");

const st = await page.evaluate(() => ({
  url: location.href,
  title: document.title,
  hasTextarea: !!document.querySelector(".el-textarea__inner"),
  hasSubmit: !!document.querySelector("button.submit-btn"),
  hasClear: !!document.querySelector("button.clear-btn"),
  hasSeg: !!document.querySelector(".txt-segment-box"),
  alert: document.querySelector(".el-alert__description")?.innerText?.trim() || "",
  buttons: Array.from(document.querySelectorAll("button")).map((b) => (b.innerText || "").trim()).filter(Boolean).slice(0, 12),
  body: (document.body.innerText || "").replace(/\n+/g, " ").slice(0, 260),
}));
console.log(JSON.stringify(st, null, 2));