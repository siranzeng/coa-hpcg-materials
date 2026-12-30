# HPCG SpMV/CSR 项目资料

选题已确认，单机 CPU/OpenMP 基线、性能剖析、等待策略、紧凑 CSR、SYMGS 逐层观测和最细层波前验证已完成。波前对照复跑后待验收。项目计划和实验记录使用资料仓库，基线构建与运行脚本保存在独立的核心仓库。

- [选题预研](选题预研.md)与[机器环境探测](环境探测.log)
- [上游版本、issue、数据来源和许可](upstream/核对记录.md)
- [基线实验记录及原始数据入口](experiments/baseline/README.md)
- [性能剖析与优化假设](experiments/profiling/README.md)
- [实验 1 等待策略对照](experiments/wait-policy/README.md)
- [实验 2 紧凑 CSR 对照](experiments/compact-csr/README.md)
- [MG 平滑器逐层计时和并行方案](experiments/symgs-timing/README.md)
- [实验 3 最细层 SYMGS 波前对照](experiments/symgs-wavefront/README.md)
- [阶段报告草稿](report/报告草稿.md)
