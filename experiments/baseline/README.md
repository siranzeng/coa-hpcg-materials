# CPU/OpenMP 基线实验

在 Windows 平衡电源方案和电池供电下，Ubuntu 24.04.5 LTS WSL 2 使用官方 HPCG 3.1 的 GCC_OMP 配方构建并执行。固定 64×64×64 网格、单进程和 4 线程，vCPU 绑在 0、2、4、6。预热一次，再独立运行五次，每次请求约 5 秒的 CG 计时。该时间用于验证并建立课程初始基线。

- [上游版本、issue、输入及许可](../../upstream/核对记录.md)
- [原始运行目录](reference/)和[输入与运行参数](reference/settings.txt)
- [实际构建与链接证据](reference/build.log)、[OpenMP 运行库](reference/dependencies.log)、[宿主供电记录](host-power.log)
- [首次按原样配方构建日志](upstream-make-attempt.log)
- [五次测量的 CSV](runs.csv)和[证据文件校验清单](SHA256SUMS)
- [六章报告草稿](../../report/报告草稿.md)

三类数值记录分别对应顶层 SpMV 单次时延、顶层 SpMV 吞吐和 HPCG 带开销的总评分。每次运行保留上游文本报告、过程日志和控制台输出。四项数值校验均通过。当前阶段完成基线复现与初始波动量化，待确认后进入剖析阶段。
