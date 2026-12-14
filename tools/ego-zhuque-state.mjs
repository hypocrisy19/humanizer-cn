// 看当前朱雀页面停在哪一步（验证码弹窗长什么样）
const task = await taskSpace("zhuque-detect-20261029");
const page = task.page("p1");

const state = await page.evaluate(() => {
  const body = document.body.innerText || "";
  const dialogs = Array.from(document.querySelectorAll(".el-dialog__wrapper"))
    .filter((d) => d.offsetParent !== null)
    .map((d) => (d.innerText || "").replace(/\s+/g, " ").slice(0, 120));
  const caps = Array.from(document.querySelectorAll("iframe"))
    .map((f) => ({ src: (f.src || "").slice(0, 60), w: Math.round(f.getBoundingClientRect().width), h: Math.round(f.getBoundingClientRect().height) }));
  const ta = document.querySelector(".el-textarea__inner");
  return {
    textareaLen: ta ? ta.value.length : -1,
    dialogs,
    caps,
    mention: body.match(/.{0,20}(验证|拖动|滑块|完成).{0,20}/g)?.slice(0, 5) || [],
    quotaText: (Array.from(document.querySelectorAll("button")).map((b) => b.innerText).find((t) => t.includes("立即检测")) || "(无)"),
  };
});
console.log(JSON.stringify(state, null, 2));