// 朱雀页侦察 2：不重新导航（上一轮超时但已提交），直接看当前 DOM
const task = await taskSpace("zhuque-detect-20261029");
const page = task.page("p1");

console.log("URL", await page.url());
await page.waitForTimeout(3000);

const info = await page.evaluate(() => {
  const pick = (el) => ({
    tag: el.tagName.toLowerCase(),
    id: el.id || "",
    cls: (el.className || "").toString().slice(0, 50),
    ph: (el.getAttribute("placeholder") || "").slice(0, 40),
    text: (el.innerText || el.textContent || "").trim().replace(/\s+/g, " ").slice(0, 40),
    type: el.getAttribute("type") || "",
  });
  return {
    ready: document.readyState,
    title: document.title,
    textareas: Array.from(document.querySelectorAll("textarea")).map(pick),
    inputs: Array.from(document.querySelectorAll("input")).slice(0, 8).map(pick),
    clickables: Array.from(document.querySelectorAll("button, [role=button], .btn, .detect-btn, a"))
      .slice(0, 30).map(pick),
    bodyText: (document.body.innerText || "").replace(/\n{2,}/g, "\n").slice(0, 800),
  };
});
console.log(JSON.stringify(info, null, 2));