// 尝试读出饼图的数值（ECharts canvas 里的比例）
const task = await taskSpace("zhuque-detect-20261029");
const page = task.page("p1");

const info = await page.evaluate(() => {
  const out = { hasEcharts: !!window.echarts, charts: [] };
  const dom = document.querySelector(".pie-chart");
  if (window.echarts && dom) {
    try {
      const inst = window.echarts.getInstanceByDom(dom);
      if (inst) {
        const opt = inst.getOption();
        out.charts.push({ series: opt.series, title: opt.title, tooltip: opt.tooltip });
      } else {
        out.charts.push("no instance");
      }
    } catch (e) {
      out.charts.push("ERR " + e.message);
    }
  }
  out.domAttrs = dom ? dom.getAttribute("_echarts_instance_") : null;
  // 分段颜色统计
  const seg = document.querySelector(".txt-segment-box");
  if (seg) {
    out.segments = Array.from(seg.children).map((s) => ({
      cls: s.className,
      len: (s.innerText || "").length,
      head: (s.innerText || "").slice(0, 18),
    }));
  }
  return out;
});
console.log(JSON.stringify(info, null, 2).slice(0, 3000));