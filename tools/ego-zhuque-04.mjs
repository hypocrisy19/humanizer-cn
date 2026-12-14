// 朱雀页侦察 4：定位编辑区（样例文本所在的元素及其祖先）
const task = await taskSpace("zhuque-detect-20261029");
const page = task.page("p1");

const info = await page.evaluate(() => {
  const out = {};
  const all = Array.from(document.querySelectorAll("div, section, article"));
  const holder = all.find((el) => (el.innerText || "").startsWith("我与父亲不相见"));
  out.holder = holder ? { cls: holder.className, id: holder.id, tag: holder.tagName } : null;

  const chain = [];
  let node = holder;
  for (let i = 0; node && i < 6; i += 1) {
    chain.push({
      tag: node.tagName.toLowerCase(),
      cls: (node.className || "").toString().slice(0, 70),
      id: node.id || "",
      editable: node.getAttribute("contenteditable"),
      role: node.getAttribute("role") || "",
      len: (node.innerText || "").length,
    });
    node = node.parentElement;
  }
  out.chain = chain;

  out.candidates = Array.from(document.querySelectorAll("[class*=text], [class*=editor], [class*=input], [role=textbox]"))
    .slice(0, 20)
    .map((el) => ({
      tag: el.tagName.toLowerCase(),
      cls: (el.className || "").toString().slice(0, 60),
      role: el.getAttribute("role") || "",
      ce: el.getAttribute("contenteditable"),
      len: (el.innerText || "").length,
    }));

  return out;
});
console.log(JSON.stringify(info, null, 2));