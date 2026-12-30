# 课程项目报告

正式报告按课程 LaTeX 模板组织为六章。报告源码引用同目录的 reproduction-results.tex，绘图依赖 CTeX、TikZ 和 PGFPlots。使用 XeLaTeX 连续编译两次。

    xelatex -interaction=nonstopmode -halt-on-error project-report.tex
    xelatex -interaction=nonstopmode -halt-on-error project-report.tex

公开源码使用封面占位字段。本地提交版可通过 XeLaTeX 的入口参数定义 \SubmissionInfo，指向填写了 \LeaderName、\LeaderId、\MemberName、\MemberId、\ForkRepo、\CoreRepo、\MaterialsRepo 和 \PrLink 的 TeX 文件。报告数据来源见目录 [experiments](../experiments/)。
