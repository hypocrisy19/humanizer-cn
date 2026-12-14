// 朱雀检测页侦察：打开页面，打印标题、输入框和按钮
const task = await taskSpace("zhuque-detect-20261029");
const page = task.page("p1");

await page.goto("https://matrix.tencent.com/ai-detect/");
await page.waitForLoadState?.("load").catch(() => {});
await page.waitForTimeout(2500);

console.log("TITLE", await page.title());
console.log("URL", await page.url());

const info = await page.evaluate(() => {
  const pick = (el) => ({
    tag: el.tagName.toLowerCase(),
    id: el.id || "",
    cls: (el.className || "").toString().slice(0, 60),
    ph: el.getAttribute("placeholder") || "",
    text: (el.innerText || el.textContent || "").trim().slice(0, 40),
    type: el.getAttribute("type") || "",
  });
  return {
    textareas: Array.from(document.querySelectorAll("textarea")).map(pick),
    inputs: Array.from(document.querySelectorAll("input")).slice(0, 10).map(pick),
    buttons: Array.from(document.querySelectorAll("button, [role=button], .btn, a")).slice(0, 25).map(pick),
    bodyText: (document.body.innerText || "").slice(0, 600),
  };
});
console.log(JSON.stringify(info, null, 2));