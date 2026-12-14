// 接管任务空间并查看当前页面状态（用户回复「继续」后运行）
const task = await taskSpace("zhuque-detect-20261029");
const spaceId = task.spaceId;
const resumed = await takeOverTaskSpace(spaceId);
const page = resumed.page("p1");

const st = await page.evaluate(() => {
  const alert = document.querySelector(".el-alert__description");
  const seg = document.querySelector(".txt-segment-box");
  const ta = document.querySelector(".el-textarea__inner");
  const cap = document.querySelector("iframe[src*=captcha]");
  const r = cap ? cap.getBoundingClientRect() : null;
  return {
    alert: alert ? alert.innerText.trim() : "",
    textareaLen: ta ? ta.value.length : -1,
    hasSeg: !!seg,
    segCls: seg ? Array.from(seg.children).map((c) => c.className) : [],
    captchaRect: r ? { x: Math.round(r.x), y: Math.round(r.y), w: Math.round(r.width), h: Math.round(r.height) } : null,
    quota: (Array.from(document.querySelectorAll("button")).map((b) => b.innerText).find((t) => t.includes("立即检测")) || "none"),
  };
});
console.log("SPACE", spaceId);
console.log("STATE", JSON.stringify(st, null, 2));