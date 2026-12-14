// 朱雀页侦察 3：找输入区（可能是 contenteditable / iframe），确认额度文案
const task = await taskSpace("zhuque-detect-20261029");
const page = task.page("p1");

const info = await page.evaluate(() => {
  const out = { iframes: [], editables: [], textareas: [], quota: "" };

  document.querySelectorAll("iframe").forEach((f) => out.iframes.push(f.src || "(no src)"));

  document.querySelectorAll("[contenteditable]").forEach((el) => {
    out.editables.push({
      tag: el.tagName.toLowerCase(),
      ce: el.getAttribute("contenteditable"),
      cls: (el.className || "").toString().slice(0, 60),
      id: el.id || "",
      textLen: (el.innerText || "").length,
      preview: (el.innerText || "").slice(0, 30),
    });
  });

  document.querySelectorAll("textarea").forEach((el) => {
    out.textareas.push({ cls: el.className, ph: el.placeholder, len: el.value.length });
  });

  const btn = Array.from(document.querySelectorAll("button"))
    .find((b) => (b.innerText || "").includes("立即检测"));
  out.quota = btn ? btn.innerText.trim() : "(找不到检测按钮)";

  const sample = Array.from(document.querySelectorAll("*"))
    .filter((el) => el.children.length === 0 && (el.innerText || "").length > 200)
    .slice(0, 3)
    .map((el) => ({
      tag: el.tagName.toLowerCase(),
      cls: (el.className || "").toString().slice(0, 50),
      len: el.innerText.length,
    }));
  out.longTextNodes = sample;

  return out;
});
console.log(JSON.stringify(info, null, 2));