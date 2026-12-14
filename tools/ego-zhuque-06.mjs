// 朱雀页侦察 6：看右卡片（可能是输入区）
const task = await taskSpace("zhuque-detect-20261029");
const page = task.page("p1");

const info = await page.evaluate(() => {
  const right = document.querySelector(".card-right");
  return {
    text: right ? right.innerText : null,
    html: right ? right.outerHTML.slice(0, 1500) : null,
    textareas: document.querySelectorAll("textarea").length,
    textareaInfo: Array.from(document.querySelectorAll("textarea")).map((t) => ({
      cls: t.className, ph: t.placeholder, len: t.value.length,
    })),
  };
});
console.log(JSON.stringify(info, null, 2));

const tree = await page.evaluate(() => {
  const walk = (el, d) => {
    if (d > 4) return null;
    return {
      t: el.tagName.toLowerCase(),
      c: (el.className || "").toString().slice(0, 40),
      len: (el.innerText || "").length,
      kids: Array.from(el.children).map((k) => walk(k, d + 1)).filter(Boolean),
    };
  };
  const r = document.querySelector(".card-right");
  return r ? walk(r, 0) : null;
});
console.log(JSON.stringify(tree, null, 2).slice(0, 2500));