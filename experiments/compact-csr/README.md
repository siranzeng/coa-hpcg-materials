# 实验 2 · 紧凑 CSR

本轮比较上游原版与最细层顶层 SpMV 的紧凑 CSR 优化。两版均用官方 GCC_OMP 配方和 ACTIVE 策略。完整数值校验在正式计时前执行，之后各做 1 次预热和 6 次配对交错测量。

- [结果与分析](分析草稿.md)
- [逐次结果](analysis/runs.csv) · [配对结果](analysis/pairs.csv) · [汇总](analysis/summary.json)
- [参数与二进制 SHA-256](raw/comparison-settings.txt) · [运行顺序](raw/run-order.csv) · [供电记录](host-power.log)
- [原版构建命令](raw/reference-build/build.log) · [CSR 构建命令](raw/csr-build/build.log)
- [逐行对照、对角线和释放测试](raw/validation/unit-run.log) · [两版上游验证](raw/validation/)
- [原始标准输出和 HPCG 原生报告](raw/measure/) · [证据校验清单](SHA256SUMS)

## 复现

核心仓库的 CSR 源码提交为 ed3fd01206a35e68e4eb722d9c62a6f5659acaa9。构建从 Git 对象提取源码，上游参考实现保持原文件。核心仓库 course/README.md 说明构建、验证、配对计时和汇总命令。原版可从锁定的上游源码重建，本轮沿用之前验证过的参考二进制及其原始构建日志。

HPCG 的 Optimization phase time (sec) 覆盖 OptimizeProblem 的转换工作。新增 CSR 缓冲区大小取自上游 OptimizeProblem 内存项，原来的矩阵行数组继续用于参考 SpMV 和预条件器。
