# HPCG SpMV/CSR 项目资料

提交版本为紧凑 CSR。电池主实验的顶层 SpMV 加速比为 1.149×，接电洁净复验为 1.227×。最细层波前并行经两批验证后记录为负结果。基线构建、测试和运行脚本在配套核心仓库。

- [选题预研](选题预研.md)与[机器环境探测](环境探测.log)
- [上游版本、issue、数据来源和许可](upstream/核对记录.md)
- [基线实验记录及原始数据入口](experiments/baseline/README.md)
- [性能剖析与优化假设](experiments/profiling/README.md)
- [实验 1 等待策略对照](experiments/wait-policy/README.md)
- [实验 2 紧凑 CSR 对照](experiments/compact-csr/README.md)
- [MG 平滑器逐层计时和并行方案](experiments/symgs-timing/README.md)
- [实验 3 最细层 SYMGS 波前对照](experiments/symgs-wavefront/README.md)
- [阶段报告草稿](report/报告草稿.md)
- [最终洁净重建复验](experiments/release-reproduction/README.md)
- [正式报告源码与编译方法](report/README.md)
- [答辩可编辑 PPT](slides/HPCG项目答辩.pptx)
- [评分自检](report/评分自检.md)
- [PR #90 额外构建配置验证](experiments/pr90-compatibility/README.md)

- [赵康独立异机复验](experiments/independent-reproduction/README.md)
