// 读取当前页面结果的文本长度，判断是第几篇
const task = await taskSpace("zhuque-detect-20261029");
const page = task.page("p1");
const st = await page.evaluate(() => {
  const seg = document.querySelector(".txt-segment-box");
  return {
    total: seg ? (seg.innerText || "").length : 0,
    parts: seg ? Array.from(seg.children).map((c) => ({ cls: c.className.replace("txt-segmentType-", ""), len: (c.innerText || "").length })) : [],
    head: seg ? (seg.innerText || "").slice(0, 30) : "",
    quota: (Array.from(document.querySelectorAll("button")).map((b) => b.innerText).find((t) => t.includes("立即检测")) || ""),
  };
});
console.log(JSON.stringify(st));