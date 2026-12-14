// 朱雀页侦察 5：打印检测区结构树（两层），找输入框
const task = await taskSpace("zhuque-detect-20261029");
const page = task.page("p1");

const tree = await page.evaluate(() => {
  const walk = (el, depth) => {
    if (depth > 3) return null;
    return {
      t: el.tagName.toLowerCase(),
      c: (el.className || "").toString().slice(0, 48),
      len: (el.innerText || "").length,
      kids: Array.from(el.children).map((k) => walk(k, depth + 1)).filter(Boolean),
    };
  };
  const root = document.querySelector(".detect-box") || document.body;
  return walk(root, 0);
});
console.log(JSON.stringify(tree, null, 2).slice(0, 4000));

const probe = await page.evaluate(() => {
  const box = document.querySelector(".txt-segment-box");
  if (!box) return { found: false };
  const before = { ce: box.getAttribute("contenteditable"), tag: box.tagName };
  box.focus?.();
  return {
    found: true,
    before,
    active: document.activeElement ? document.activeElement.className : null,
    ceAfterFocus: box.getAttribute("contenteditable"),
    childTags: Array.from(box.children).slice(0, 5).map((c) => c.tagName + "." + c.className),
    html: box.outerHTML.slice(0, 400),
  };
});
console.log("PROBE", JSON.stringify(probe, null, 2));