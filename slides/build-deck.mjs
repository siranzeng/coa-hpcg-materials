import fs from "node:fs/promises";
import path from "node:path";
import os from "node:os";
import { createRequire } from "node:module";
import { pathToFileURL } from "node:url";

const [materials, workspaceDir] = process.argv.slice(2);
const skill = process.env.PRESENTATIONS_SKILL_DIR;
const modules = process.env.RUNTIME_NODE_MODULES;
if (!materials || !workspaceDir || !skill || !modules) {
  throw new Error("Supply the materials and workspace paths and the presentation runtime paths.");
}
const fromRuntime = createRequire(path.join(modules, "__runtime__.cjs"));
const { Presentation, PresentationFile } = await import(pathToFileURL(fromRuntime.resolve("@oai/artifact-tool")).href);
const tool = await import(pathToFileURL(path.join(skill, "container_tools", "artifact_tool_utils.mjs")).href);
const layouts = await import(pathToFileURL(path.join(skill, "container_tools", "native_layout_slots.mjs")).href);

const color = {
  background: "#F6F9FA", white: "#FFFFFF", ink: "#142D40", mute: "#526879",
  teal: "#007C75", tealLight: "#91D7CD", steel: "#536E84", line: "#DCE6EA",
  rust: "#A34B30", dark: "#102B3B", light: "#DCEBF0",
};
const family = "Microsoft YaHei";
const size = { width: 1280, height: 720 };
const deck = Presentation.create({ slideSize: size });
const build = path.join(workspaceDir, "build", "release-slides");
const output = path.join(materials, "slides", "HPCG项目答辩.pptx");
const candidate = path.join(build, "candidate.pptx");

const contentMaster = deck.masters.add("Course results");
const content = deck.layouts.add("Results");
content.setParentLayoutId(contentMaster.id);
const coverMaster = deck.masters.add("Course cover");
const coverLayout = deck.layouts.add("Cover");
coverLayout.setParentLayoutId(coverMaster.id);

const font = (points, fill = color.ink, bold = false) => ({
  fontFamily: family, typeface: family, fontSize: String(points) + "pt",
  color: fill, bold, insets: 0, verticalAlignment: "top",
});
const textSlot = (layout, name, type, index, position, style) =>
  layouts.defineLayoutSlot(layout, { name, type, index, position, style });
const title = textSlot(content, "Title", "title", 0,
  { left: 74, top: 53, width: 1130, height: 60 }, font(32, color.ink, true));
const subtitle = textSlot(content, "Subtitle", "subtitle", 1,
  { left: 76, top: 122, width: 1110, height: 46 }, font(18, color.mute));
const coverTitle = textSlot(coverLayout, "Title", "title", 0,
  { left: 85, top: 188, width: 1088, height: 210 }, font(49, color.white, true));
const coverSubtitle = textSlot(coverLayout, "Subtitle", "subtitle", 1,
  { left: 90, top: 417, width: 1060, height: 80 }, font(24, color.light));

function addBox(slide, text, x, y, w, h, style, name = "Text") {
  const shape = slide.shapes.add({
    name, geometry: "textbox", position: { left: x, top: y, width: w, height: h },
    fill: "none", line: { fill: "none", width: 0 },
  });
  shape.text = text;
  shape.text.style = style;
  return shape;
}
function rect(slide, x, y, w, h, fill, name = "Rectangle") {
  return slide.shapes.add({
    name, geometry: "rect", position: { left: x, top: y, width: w, height: h },
    fill, line: { fill: "none", width: 0 },
  });
}
function addNotes(slide, cues, sources) {
  slide.speakerNotes.text = tool.makeSpeakerNotesParagraphs({ cues, sources });
}
function body(headline, subheadline, source) {
  for (const value of [headline, subheadline]) {
    if (/[。.]$/.test(value)) throw new Error("An authored heading ends in a period.");
  }
  const s = deck.slides.add({ layoutId: content.id });
  s.background.fill = color.background;
  layouts.fillLayoutSlot(s, title, headline);
  layouts.fillLayoutSlot(s, subtitle, subheadline);
  addBox(s, source, 76, 657, 1099, 24, { ...font(10.5, color.mute), italic: true }, "Source");
  return s;
}
function panel(slide, titleText, bodyText, x, y, width) {
  addBox(slide, titleText, x, y, width, 34, font(20, color.ink, true), "Panel heading");
  addBox(slide, bodyText, x, y + 50, width, 98, font(17, color.mute));
}
function large(slide, value, label, x, y, w, accent = color.teal) {
  addBox(slide, value, x, y, w, 94, font(48, accent, true));
  addBox(slide, label, x + 2, y + 98, w - 4, 65, font(19, color.ink));
}
function flowBox(slide, name, detail, x, y, fill) {
  rect(slide, x, y, 290, 124, fill, name + " box");
  addBox(slide, name, x + 18, y + 16, 252, 36, font(20, color.ink, true), "Panel heading");
  addBox(slide, detail, x + 18, y + 63, 250, 52, font(16, color.mute));
}
function arrow(slide, x, y) {
  slide.shapes.add({
    name: "Dataset flow arrow", geometry: "rightArrow",
    position: { left: x, top: y, width: 40, height: 23 },
    fill: color.teal, line: { fill: "none", width: 0 },
  });
}
const readData = (stage, file = "summary.json") =>
  fs.readFile(path.join(materials, "experiments", stage, "analysis", file), "utf8");
const csr = JSON.parse(await readData("compact-csr"));
const reproduced = JSON.parse(await readData("release-reproduction"));
const wave = JSON.parse(await readData("symgs-wavefront"));
const prof = JSON.parse(await readData("profiling"));
const waits = JSON.parse(await readData("wait-policy"));
const median = (d, variant, key) => d[variant][key].median;
const fixed = (value, decimals = 3) => value.toFixed(decimals);
const csv = (await readData("compact-csr", "runs.csv")).trim().split(/\r?\n/).map(row => row.split(","));
const [columns, ...pairs] = csv;
const byVariant = (variant) => pairs.filter(row => row[columns.indexOf("variant")] === variant)
  .sort((a, b) => Number(a[0]) - Number(b[0])).map(row => Number(Number(row[columns.indexOf("spmv_ms_per_call")]).toFixed(6)));
const chartText = { typeface: family, fontFamily: family, fontSize: "14pt", color: color.mute };
const chartGrid = { style: "solid", fill: color.line, width: 1 };

{
  const s = deck.slides.add({ layoutId: coverLayout.id });
  s.background.fill = color.dark;
  addBox(s, "计算机组成与体系结构课程项目  /  #5", 90, 93, 1030, 35, font(17, color.tealLight));
  layouts.fillLayoutSlot(s, coverTitle, "HPCG SpMV/CSR 优化\n与 Roofline 分析");
  layouts.fillLayoutSlot(s, coverSubtitle, "单机 CPU 上的布局收益与多重网格瓶颈");
  addBox(s, "曾思填  赵康", 92, 525, 660, 40, font(21, color.white));
  addBox(s, "四川大学  2026 年 12 月 30 日", 94, 590, 800, 32, { ...font(16, color.light), italic: true });
  addNotes(s, ["开场介绍研究问题。我们测量稀疏布局对单次 SpMV 和完整 CG 的影响，并验证最细层平滑器的并行尝试。"],
    ["第 8 讲课程项目第五类。HPCG 基线提交 114602d458d1034faa52b71e4c15aba9b3a17698。"]);
}
{
  const s = body("紧凑 CSR 的内核收益通过跨批次复验", "固定 64³ 网格、四线程、vCPU 0/2/4/6 与 ACTIVE", "数据来源　紧凑 CSR 主实验与最终版本洁净重建复验");
  large(s, fixed(csr.comparison.spmv_speedup_median_ratio) + "×", "电池供电主实验", 90, 214, 510);
  large(s, fixed(reproduced.comparison.spmv_speedup_median_ratio) + "×", "接电洁净重建复验", 676, 214, 510);
  rect(s, 621, 233, 1, 310, color.line, "Batch separator");
  panel(s, "每组 6 对，SpMV 均更快", "2.935 到 2.555 ms/次\nCG 归一化墙钟 1.762 到 1.740 s", 90, 426, 482);
  panel(s, "重新构建两版并通过数值校验", "2.570 到 2.094 ms/次\nCG 归一化墙钟 1.537 到 1.499 s", 676, 426, 485);
  addNotes(s, ["两批独立计算加速比。CG 的统一口径是每 50 次实际迭代。接电批次用于确认变化方向。"],
    ["资料仓库 experiments/compact-csr/analysis/summary.json。", "资料仓库 experiments/release-reproduction/analysis/summary.json。"]);
}
{
  const s = body("CSR 改变顶层 SpMV 的存储布局", "连续保存行偏移、列下标和系数，维持原行内次序", "数据来源　HPCG 官方入口、紧凑 CSR 提交 ed3fd01");
  flowBox(s, "三维稀疏输入", "262,144 个方程\n6,859,000 个非零元", 80, 233, "#EAF1F5");
  arrow(s, 391, 284);
  flowBox(s, "OptimizeProblem", "生成紧凑 CSR 的三条连续数组", 452, 233, "#CFECE7");
  arrow(s, 773, 284);
  flowBox(s, "顶层 SpMV", "按行 OpenMP 并行，读取连续区间", 837, 233, "#CFECE7");
  panel(s, "原布局用于 MG 和参考校验", "粗网格继续用上游参考路径。\n保留原矩阵使两条路径都能验证。", 85, 425, 545);
  panel(s, "数值校验覆盖对角线变化", "TestCG 放大及恢复对角线时，同步更新 CSR 副本。", 664, 425, 526);
  addNotes(s, ["同一配置比较切换的是顶层 SpMV 的布局。对角线同步由实际 TestCG 路径验证。"],
    ["核心仓库提交 ed3fd01206a35e68e4eb722d9c62a6f5659acaa9。", "HPCG src/TestCG.cpp 和 src/ComputeSPMV_ref.cpp。"]);
}
{
  const s = body("电池批次的六对 SpMV 均提速", "顶层 SpMV 时延（ms/次），同配对轮次", "数据来源　紧凑 CSR 实验逐次 CSV");
  const chart = s.charts.add("line", {
    position: { left: 77, top: 195, width: 720, height: 376 },
    categories: ["1", "2", "3", "4", "5", "6"],
    series: [
      { name: "上游参考", values: byVariant("reference"), fill: color.steel,
        line: { style: "solid", fill: color.steel, width: 3 }, marker: { symbol: "square", size: 7 } },
      { name: "紧凑 CSR", values: byVariant("csr"), fill: color.teal,
        line: { style: "solid", fill: color.teal, width: 3 }, marker: { symbol: "circle", size: 7 } },
    ],
    hasLegend: true, legend: { position: "top", textStyle: chartText },
    yAxis: { min: 2.4, max: 3.2, majorUnit: 0.2, numberFormatCode: "0.0",
      textStyle: chartText, majorGridlines: chartGrid },
    xAxis: { textStyle: chartText }, chartFill: color.background,
  });
  tool.applyPresentationChartFont(chart, { fontFamily: family });
  panel(s, "SpMV 吞吐增加 14.86%", "4.675 到 5.369 GFLOP/s。CG 归一化墙钟下降 1.24%。", 825, 203, 362);
  panel(s, "转换需要摊销", "准备中位数 65.87 ms，额外 79.50 MiB，估算约 174 次调用摊平。", 825, 416, 362);
  addNotes(s, ["强调时延中位数降幅 12.94%，逐对加速比范围 1.083 到 1.174。应用层的收益受顶层 SpMV 的时间占比限制。"],
    ["资料仓库 experiments/compact-csr/analysis/runs.csv 逐对延迟。", "资料仓库 experiments/compact-csr/analysis/summary.json 中位数与转换开销。"]);
}
{
  const s = body("MG 占 CG 墙钟的 89.51%", "把整段墙钟、CPU 时钟采样与带宽参照分别解读", "数据来源　参考版性能剖析、STREAM Triad 与逐层观测");
  large(s, fixed(prof.stat.mg_pct.median, 2) + "%", "CG 墙钟中的 MG", 88, 214, 490);
  large(s, fixed(prof.stream.triad_best_gb_s.median, 2) + " GB/s", "STREAM Triad 中位数", 659, 214, 510);
  rect(s, 605, 228, 1, 301, color.line, "Panel separator");
  panel(s, "单独测得最细层是主要热点", "最细层占全部 SYMGS 墙钟 89.70%。用户态采样另定位到 libgomp 自旋循环。", 88, 423, 493);
  panel(s, "Roofline 对照使用两种字节模型", "操作强度 0.0985–0.159 FLOP/B，对应流式带宽参照 5.68–9.15 GFLOP/s。", 659, 423, 510);
  addNotes(s, ["CPI 需要 cycles 与 instructions。当前 WSL 读取这两项失败，因此以软件时钟和分段计时作为证据。"],
    ["资料仓库 experiments/profiling/analysis/summary.json。", "资料仓库 experiments/symgs-timing/analysis/summary.json。", "https://www.cs.virginia.edu/stream/ref.html"]);
}
{
  const s = body("PASSIVE 减少忙等和累计 CPU 时间", "同一参考二进制，各预热后交错计数和采样 6 次", "数据来源　OpenMP 等待策略配对实验");
  const values = [
    ["测试指标", "ACTIVE", "PASSIVE"],
    ["CPU 时间（CPU·s）", fixed(waits.stat.ACTIVE.task_cpu_s.median, 2),
      fixed(waits.stat.PASSIVE.task_cpu_s.median, 2)],
    ["CG（s/50 次迭代）", fixed(waits.stat.ACTIVE.cg_s_per_50_iterations.median),
      fixed(waits.stat.PASSIVE.cg_s_per_50_iterations.median)],
    ["SpMV（ms/次）", fixed(waits.stat.ACTIVE.spmv_ms_per_call.median),
      fixed(waits.stat.PASSIVE.spmv_ms_per_call.median)],
    ["已定位忙等指令的采样权重", "55.145%", "0%"],
  ];
  const table = s.tables.add({ rows: values.length, columns: 3, left: 82, top: 212,
    width: 714, height: 322, columnWidths: [392, 160, 162], values });
  table.styleOptions = { headerRow: false, firstColumn: false, bandedRows: false };
  table.borders.assign({ fill: color.line, style: "solid", width: 1 });
  for (let row = 0; row < values.length; row++) {
    table.rows[row].height = row === 0 ? 60 : 63;
    for (let col = 0; col < 3; col++) {
      const cell = table.getCell(row, col);
      cell.fill = row === 0 ? color.dark : row % 2 ? color.white : "#EBF2F5";
      cell.text.style = {
        ...font(17, row === 0 ? color.white : color.ink, row === 0),
        alignment: col === 0 ? "left" : "right", verticalAlignment: "middle",
      };
    }
  }
  large(s, "−63.71%", "PASSIVE 累计 CPU 时间", 842, 235, 332);
  addBox(s, "布局实验固定 ACTIVE，等待策略作为独立变量记录。", 844, 452, 318, 80, font(17, color.mute));
  addNotes(s, ["采样仅在先前确认的 libgomp 忙等指令上统计。PASSIVE 的 7510 个样本没有命中该指令。"],
    ["资料仓库 experiments/wait-policy/analysis/summary.json。"]);
}
{
  const s = body("最细层波前并行增加 MG 与 CG 墙钟", "两批配对均出现退化，下面为接电复跑的等工作量比较", "数据来源　最细层 SYMGS 波前原生计时与独立观测");
  const chart = s.charts.add("bar", {
    position: { left: 78, top: 189, width: 708, height: 382 },
    categories: ["MG 墙钟", "CG 墙钟"],
    series: [
      { name: "CSR（s/50 次）", values: ["mg_s_per_50","cg_s_per_50"].map(k => Number(fixed(median(wave.native,"csr",k)))),
        fill: color.teal, valuesFormatCode: "0.000" },
      { name: "波前（s/50 次）", values: ["mg_s_per_50","cg_s_per_50"].map(k => Number(fixed(median(wave.native,"wavefront",k)))),
        fill: color.rust, valuesFormatCode: "0.000" },
    ],
    barOptions: { direction: "column", grouping: "clustered" },
    hasLegend: true, legend: { position: "top", textStyle: chartText },
    yAxis: { min: 0, max: 2, majorUnit: 0.5, textStyle: chartText, majorGridlines: chartGrid },
    xAxis: { textStyle: chartText }, dataLabels: { showValue: true, position: "outEnd",
      numberFormatCode: "0.000", textStyle: chartText },
    chartFill: color.background,
  });
  tool.applyPresentationChartFont(chart, { fontFamily: family });
  panel(s, "最细层 SYMGS 为 0.745×", "11.605 到 15.569 ms/次。442 个波次，两趟扫描合计 884 次同步。", 824, 211, 374);
  panel(s, "数值校验通过", "逐元素误差为 0，HPCG 四项通过。准备开销中位数 11.075 ms。", 824, 411, 374);
  addNotes(s, ["同步次数来自实现，实测定位到最细层，访存和同步开销需独立归因。"],
    ["资料仓库 experiments/symgs-wavefront/analysis/summary.json 与 first-run/analysis/summary.json。"]);
}
{
  const s = body("提交版本采用紧凑 CSR", "保留已验证的波前负结果及全部可复现证据", "数据来源　核心仓库源码、课程实验日志与报告");
  large(s, "1.149×", "电池主实验的顶层 SpMV 加速比", 86, 211, 527);
  panel(s, "复现入口固定版本与实验条件", "由核心仓库 course/README.md 重建两版、先做数值测试，再执行配对和汇总。", 673, 217, 505);
  panel(s, "后续验证条件", "第二台授权机器到位后开展跨机器复现及两节点对照。", 673, 413, 501);
  addBox(s, "接电洁净复验为 1.227×", 90, 434, 490, 36, font(17, color.mute));
  addNotes(s, ["结尾说明能够复现实验的两个入口，数值验证日志和各阶段 CSV 都已归档。"],
    ["紧凑 CSR 源码 ed3fd01，复现脚本 4129581。", "正式报告结论及 AI 使用说明。"]);
}

for (const [i, slide] of deck.slides.items.entries()) {
  const png = await deck.export({ slide, format: "png", scale: 1 });
  await fs.writeFile(path.join(build, "slide-" + String(i + 1).padStart(2, "0") + ".png"), new Uint8Array(await png.arrayBuffer()));
}
await (await PresentationFile.exportPptx(deck)).save(candidate);
if (process.env.EXPORT_DRAFT_ONLY !== "1") {
  const tools = path.join(skill, "container_tools");
  const requirement = {
    explicitTotalSlideCount: 8, requiredNativeTableOwnerSlides: [6], requiredNativeChartOwnerSlides: [4, 7],
    materializeLiteralChartWorkbooks: true,
    chartSources: {
      "ppt/slides/charts/chart1.xml": "紧凑 CSR 电池批次 experiments/compact-csr/analysis/runs.csv，按配对和版本的 SpMV 时延（ms/次）。",
      "ppt/slides/charts/chart2.xml": "波前接电复跑 experiments/symgs-wavefront/analysis/summary.json，原生系列每 50 次迭代的 MG 与 CG 墙钟中位数（秒）。",
    },
  };
  const staging = await fs.mkdtemp(path.join(os.tmpdir(), "hpcg-slides-"));
  const stagedCandidate = path.join(staging, "candidate.pptx");
  const stagedOutput = path.join(staging, "output", "validated.pptx");
  const stagedReceipt = path.join(staging, "deck-validation.json");
  try {
    await fs.mkdir(path.dirname(stagedOutput));
    await fs.copyFile(candidate, stagedCandidate);
    await tool.finalizePresentation({
      ...requirement, workspaceDir: staging, candidatePath: stagedCandidate, finalPath: stagedOutput,
      pythonExecutable: process.env.RUNTIME_PYTHON,
      integrityValidatorPath: path.join(tools, "inspect_presentation_package_integrity.py"),
      layoutValidatorPath: path.join(tools, "inspect_presentation_layout_geometry.py"),
      layoutArgs: ["--expected-slide-size-emu", "12192000,6858000", "--validate-bullet-geometry",
        "--require-native-table-slide", "6"],
      fontPolicy: { basis: "design", families: [family] },
      verifyArtifactToolImport: true,
      receiptPath: stagedReceipt,
    });
    await fs.copyFile(stagedOutput, output);
    await fs.copyFile(stagedReceipt, path.join(build, "deck-validation.json"));
    console.log("Validated presentation written to " + output);
  } finally {
    if (path.dirname(staging) === os.tmpdir() && path.basename(staging).startsWith("hpcg-slides-")) {
      await fs.rm(staging, { recursive: true, force: true });
    }
  }
}
