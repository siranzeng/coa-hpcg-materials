# 实验 1 · OpenMP 等待策略

使用同一官方 HPCG 基线可执行文件，配对交错比较 OMP_WAIT_POLICY 的 ACTIVE 与 PASSIVE。两组各做 1 次不计入统计的预热和 6 次 perf stat，随后各再预热 1 次并独立做 6 次 perf record。每组 6 次分布在 6 个紧邻配对，每个测量阶段各有 3 对 ACTIVE 先运行和 3 对 PASSIVE 先运行。

- [分析草稿](分析草稿.md)
- [完整运行顺序和时间](raw/run-order.csv) · [二进制摘要及测量参数](raw/experiment-settings.txt) · [基线参数](raw/baseline-settings.txt) · [宿主供电记录](host-power.log)
- [计时与 task-clock 原始日志](raw/stat/) · [采样与符号化栈原始日志](raw/sample/)
- [逐次计时和 CPU 时间](analysis/stat-runs.csv) · [逐次采样](analysis/sample-runs.csv) · [配对差值](analysis/paired-stat-deltas.csv) · [汇总统计](analysis/summary.json)
- [证据文件校验清单](SHA256SUMS)

## 复现

沿用 profiling 阶段记录的 Ubuntu 通用 perf 6.8.12。基线二进制和 libgomp 分别用 SHA-256 与 GNU Build ID 校验。原始 DWARF 抓取包含运行时栈内存，保存在本机项目的 build/wait-policy-perf 目录，资料仓库保存逐样本符号栈文本、perf report 与 [本地抓取校验清单](raw/native-perf-sha256.txt)。以下命令在本目录执行，各输出目录应是新路径。

    python3 run_wait_policy.py /path/to/original/xhpcg ../baseline/reference/settings.txt ../wait-policy-rerun/raw /path/to/new-local-perf-capture
    python3 export_samples.py ../wait-policy-rerun/raw /path/to/new-local-perf-capture
    python3 summarize_wait_policy.py ../wait-policy-rerun/raw ../wait-policy-rerun/analysis

运行前后记录宿主供电，保持电池供电和平衡方案。GOMP_SPINCOUNT 由运行库按 OMP_WAIT_POLICY 决定，实际值见每次运行的控制台日志。[GNU libgomp 等待策略](https://gcc.gnu.org/onlinedocs/libgomp/OMP_005fWAIT_005fPOLICY.html) · [GNU libgomp 自旋计数](https://gcc.gnu.org/onlinedocs/libgomp/GOMP_005fSPINCOUNT.html)
