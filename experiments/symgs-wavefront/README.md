# 实验 3 · 最细层 SYMGS 波前并行

对照为当前紧凑 CSR，实验版只改变最细层正向和反向 SYMGS 的依赖调度。两版保留同样的 MG 粗层、原始参考内核及参数。两组在相同的供电状态、64³ 网格、4 个 OpenMP 线程、vCPU 0/2/4/6 和 ACTIVE 下交错执行。

- [实验数据与分析](分析草稿.md) · [前置方案和数值标准](../symgs-timing/方案与验收.md)
- [逐元素与完整 HPCG 验证](raw/validation/) · [正式原生 MG/CG](raw/native/) · [独立 SYMGS 观测](raw/observed/)
- [运行顺序](raw/run-order.csv) · [实验指纹及设置](raw/experiment-settings.txt) · [宿主供电记录](host-power.log) · [两秒供电采样](host-power-samples.csv)
- [首批原始记录及汇总](first-run/) · [首批汇总统计](first-run/analysis/summary.json)
- [逐次数据](analysis/runs.csv) · [配对加速比](analysis/pairs.csv) · [逐层耗时](analysis/level-timings.csv) · [汇总](analysis/summary.json) · [归档校验](SHA256SUMS)

## 复现

使用已归档 CSR 二进制及相邻对象文件，另构建 1bacbe75f325e878ce11db91d7660014d943942d。以下从本目录执行。前一阶段的 CSR 证据及观测器源文件从资料仓库相邻目录读取，构建脚本位于核心仓库。

    python3 ../../../core/course/compare_symgs_wavefront.py /path/to/csr/build/bin/xhpcg ../compact-csr/raw wavefront_observer.cpp ../symgs-wavefront-rerun/raw --wavefront-revision 1bacbe75f325e878ce11db91d7660014d943942d
    python3 summarize_wavefront.py ../symgs-wavefront-rerun/raw ../symgs-wavefront-rerun/analysis

项目当前目录的 raw 和 analysis 对应按用户指令重新执行的完整批次。两个批次各自有独立供电和运行记录。

配对前，在 64³ 的实际矩阵上对照两版逐元素平滑结果，并验证 HPCG。两套计时各自预热后交错测六对。原生二进制用于 MG/CG 正式结果，统一包装的观测二进制专门用于逐层 SYMGS。
