// 朱雀页侦察 7：真实点击左卡片 / 清空，看输入框怎么出现
const task = await taskSpace("zhuque-detect-20261029");
const page = task.page("p1");

const probe = () => page.evaluate(() => ({
  textareas: Array.from(document.querySelectorAll("textarea")).map((t) => ({
    cls: t.className, ph: t.placeholder, len: t.value.length, vis: !!t.offsetParent,
  })),
  editables: Array.from(document.querySelectorAll("[contenteditable=true]")).map((e) => ({
    cls: e.className, len: (e.innerText || "").length,
  })),
  segBox: (() => {
    const b = document.querySelector(".txt-segment-box");
    return b ? { ce: b.getAttribute("contenteditable"), len: (b.innerText || "").length } : null;
  })(),
}));

console.log("BEFORE", JSON.stringify(await probe()));

try {
  await page.click(".txt-segment-box", { label: "点击文本区" });
} catch (e) {
  console.log("CLICK_SEG_ERR", e.message.slice(0, 120));
}
await page.waitForTimeout(600);
console.log("AFTER_CLICK", JSON.stringify(await probe()));

try {
  await page.click("button.clear-btn", { label: "清空" });
  await page.waitForTimeout(800);
  console.log("AFTER_CLEAR", JSON.stringify(await probe()));
  const bodyTop = await page.evaluate(() => (document.body.innerText || "").slice(0, 300));
  console.log("BODY", JSON.stringify(bodyTop));
} catch (e) {
  console.log("CLEAR_ERR", e.message.slice(0, 120));
}