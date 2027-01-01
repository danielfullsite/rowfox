# ReportRift

**让 AI Agent 为自己的交付结果运行可执行的测试。** 即使汇总金额相同，数据中也可能有丢失的行和被修改的数值。ReportRift 按显式主键核对数据，并重新计算报告中明确声明的计数和总和。

- CSV、TSV、平面 JSON：运行时无需第三方依赖。
- XLSX：可选适配器，仅核对单元格值，不计算公式。
- 本地运行，不需要 API key，不发送文件。
- 使用经过人工审核的交付契约及源数据 SHA-256。

在下载的源代码目录中运行：

```sh
python -m reportrift demo
python -m reportrift compare examples/source.csv examples/draft.json --key id --numeric amount
```

Demo 使用完全虚构的数据。第二条命令返回 FAIL（1）：汇总相同，但数据不同。改为 `examples/fixed.json` 后返回 PASS。

本地安装：`python -m pip install .`；可选 Excel 支持：`python -m pip install ".[xlsx]"`。可以按照客户端的文档复制 [Agent Skill](../skills/reportrift/SKILL.md)，不会自动修改客户端配置。

PASS 只适用于已声明的检查，不代表事实、来源、自然语言或整个报告正确。INVALID（2）必须停止并先解决输入问题。

[English README](../README.md) · [Contract](contract.md)

0.2 新增：[本地 CSV Playground](playground.html)（下载 HTML 后打开）、分组汇总核对和可重跑的交付回执。即使总额一致，也能发现不同组之间的金额错误。
