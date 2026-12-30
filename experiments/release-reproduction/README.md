# 最终 CSR 版本洁净重建复验

从固定的官方参考提交和紧凑 CSR 提交分别提取源码，在新构建目录用相同 GCC_OMP 配方重新编译。两版通过逐行对照、对角线替换与恢复检查和完整 HPCG 四项数值验证。固定 64³、四线程、vCPU 0/2/4/6、ACTIVE、接电和平衡电源方案，两版各预热一次后各做六次交错配对。

接电独立批次的 SpMV 时延中位数由 2.570 降至 2.094 ms/次，吞吐由 5.339 升至 6.550 GFLOP/s，时延加速比 1.227×，六对同方向。50 次迭代 CG 墙钟由 1.537 降至 1.499 s，四对更快。转换中位数 47.622 ms。该结果和电池主实验分别报告。

- [数值校验](raw/validation/) · [配对运行](raw/measure/) · [供电采样](host-power-samples.csv)
- [逐次数据](analysis/runs.csv) · [配对加速比](analysis/pairs.csv) · [汇总](analysis/summary.json)
- [复验校验清单](SHA256SUMS)
