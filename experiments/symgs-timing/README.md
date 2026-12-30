# MG 平滑器观测

当前 CSR 是本阶段的原样对照。用上次构建已校验的同一批对象文件另行链接 GNU ld --wrap 计时版，分别在 CG 与 ComputeSYMGS_ref 的外部调用边界计时。包装函数转发给原始求解器和原始平滑器。优化算法仍使用已提交的 CSR 源码。

- [逐层结果和观测扰动](分析草稿.md) · [单改动方案与数值验收标准](方案与验收.md)
- [原始 SYMGS 逐层日志与 HPCG 报告](raw/measure/) · [计时版的数值验收和打点覆盖](raw/validation/console.log)
- [原始对象摘要](raw/build/csr-objects-sha256.txt) · [观测版链接命令](raw/build/observer-link.log) · [参数与二进制摘要](raw/observation-settings.txt)
- [运行顺序](raw/run-order.csv) · [供电检查](host-power.log) · [两秒供电采样](host-power-samples.csv) · [逐运行耗时](analysis/runs.csv) · [逐层 CSV](analysis/level-timings.csv) · [汇总](analysis/summary.json)
- [归档校验清单](SHA256SUMS)

## 复现

保留上一阶段 CSR 构建的 xhpcg 和相邻对象文件。从此目录执行以下命令，输出目录应是新路径。当前观测使用 64³ 网格、4 线程、vCPU 0/2/4/6 和 ACTIVE，各版预热一次，之后六对交错运行。

    python3 run_symgs_timing.py /path/to/old-build/bin/xhpcg ../compact-csr/raw ../symgs-timing-rerun/raw
    python3 summarize_symgs.py ../symgs-timing-rerun/raw ../symgs-timing-rerun/analysis

正式捕获只包括 HPCG 主程序中预条件开启且容差为零的计时 CG 调用。每次运行验证包装捕获的 CG set 数、迭代数、各层调用数及上游四项数值验证。计时器沿用 HPCG 的 mytimer，在本轮构建方式下使用 omp_get_wtime。两版从原 CSR 报告核对二进制摘要和固定设置，在同一宿主供电条件下执行。

- [首批供电变化记录](host-power-first-batch.log)与[首批原始日志](raw-power-transition/)单独归档。正式汇总使用有逐两秒供电记录的第二批。
