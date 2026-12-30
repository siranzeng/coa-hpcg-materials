# HPCG 基线 profiling

本阶段验证 WSL 可用计数器，使用原基线二进制复测，保存结果和优化假设。分析与原始证据如下。

- [性能剖析草稿](分析草稿.md)与[汇总表](analysis/)
- [计数器探测](counter-probes.log)与[WSL 环境](perf-environment.log)
- [原始 HPCG 计时、perf stat、逐样本与调用栈](reference/)
- [流式带宽原始记录](stream/)与[带宽来源和源码摘要](stream/source.txt)
- [原始内容的 SHA-256 清单](SHA256SUMS)

## 复现

基线二进制来自上一阶段构建，执行时校验 SHA-256。以本目录为工作目录，将两条命令中的可执行路径和新输出路径设为实际位置。

    python3 profile_reference.py /path/to/original/xhpcg ../baseline/reference/settings.txt ../profiling-rerun/reference
    python3 summarize_profile.py . ../profiling-analysis-rerun

原始 perf.data.gz 另存项目 build/profiling-perf-data，SHA-256 对照见 [清单](reference/native-perf-sha256.txt)。资料仓库保留每次 perf report 原文和 perf script 逐样本、含符号栈的文本导出。原生 DWARF 抓取包含当时的栈内存，单独保存在本地构建目录。每个样本目录的控制台日志包含采样数量，文本导出的条数逐次与之核对。

STREAM 5.10 由未修改的上游 C 源码编译。源码位于本地 build/profiling-stream，内容 SHA-256 为 a52bae5e175bea3f7832112af9c085adab47117f7d2ce219165379849231692b，许可随源码文件头保留。编译与绑核命令见 [build.log](stream/build.log) 与 [warmup.log](stream/warmup.log)。供电状态分别记录在 HPCG 和 STREAM 的 host-power.log。每项实验各用独立时段，保持电池供电和平衡方案。
