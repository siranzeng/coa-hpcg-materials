# PR #90 额外构建配置验证

本记录对 PR #90 的源码提交 57f11a3f0ea6e38d4e7815d9ae2d45a34f1b5f64 加测两种 CPU 构建。使用 GCC 13.3 与 GCC_OMP 配方，以 HPCG_OPTS 增加各自的宏。固定单进程、32³ 网格和 --rt=0，仅用于验证正确性。

| 构建 | 线程和 vCPU | HPCG 四项校验 | 顶层 SpMV |
| --- | --- | --- | --- |
| GCC_OMP + HPCG_CONTIGUOUS_ARRAYS | 4，0/2/4/6 | 全通过 | 紧凑 CSR |
| GCC_OMP + HPCG_NO_OPENMP | 1，0 | 全通过 | 紧凑 CSR |

每个目录均有配置、编译和运行命令、可执行文件 SHA-256 及上游报告。第二项使用相同的 GCC 构建配方，HPCG_NO_OPENMP 禁用内核中的 OpenMP 路径。公开 PR 的计时证据来自独立的正式配对实验，这里未收集可比较的性能数据。

- [连续数组构建日志](raw/contiguous-openmp/)
- [串行构建日志](raw/serial/)
- [上游 PR #90](https://github.com/hpcg-benchmark/hpcg/pull/90)
