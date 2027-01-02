<img src="../assets/brand/wordmark-light.png" width="520" alt="Rowfox">

# Rowfox

[查看交互式基准测试与原始数据](https://danielfullsite.github.io/rowfox/performance.html)。实验结果与不同版本的测量结果分别展示。
[![Indexed on TensorBlock MCP Index](https://mcp-index.tensorblock.co/v1/servers/github-danielfullsite-rowfox-604c1178/badge.svg)](https://www.tensorblock.co/mcp/servers/github-danielfullsite-rowfox-604c1178)

[**在本地核对自己的 CSV，无需安装**](https://danielfullsite.github.io/rowfox/playground.html#workspace) · 文件仅在浏览器本地处理。

[10 秒挑战](https://danielfullsite.github.io/rowfox/swap/) · [AI 电子表格奥林匹克](https://danielfullsite.github.io/rowfox/olympics/)

**0.7.3** · 每个 CSV 含 200 万行打乱顺序的数据。Rowfox 和四线程 DuckDB 适配器都找到了唯一的改动。同一台机器上预热后三次运行的中位数分别为 1.552 秒和 2.557 秒。[测试方法](../lab/DUCKDB.md) · [Excel 检查](xlsx-integrity.md) · [下载](https://github.com/danielfullsite/rowfox/releases/tag/v0.7.3)

如果 Rowfox 帮你发现了错误，欢迎在 GitHub 上给项目点星。


**让 AI Agent 为自己的交付结果运行可执行的测试。** 即使汇总金额相同，数据中也可能有丢失的行和被修改的数值。Rowfox 按显式主键核对数据，并重新计算报告中明确声明的计数和总和。

- CSV、TSV、平面 JSON：运行时无需第三方依赖。
- XLSX：可选适配器，仅核对单元格值，不计算公式。
- 本地运行，不需要 API key，不发送文件。
- 使用经过人工审核的交付契约及源数据 SHA-256。

如果已安装 [uv](https://docs.astral.sh/uv/) 和 Git，可直接运行公开源码中的演示：

```sh
uvx --from git+https://github.com/danielfullsite/rowfox rowfox demo
```

在下载的源代码目录中运行：

```sh
python -m rowfox demo
python -m rowfox compare examples/source.csv examples/draft.json --key id --numeric amount
```

Demo 使用完全虚构的数据。第二条命令返回 FAIL（1）：汇总相同，但数据不同。改为 `examples/fixed.json` 后返回 PASS。

如果使用 Node/npm，可将技能安装到当前项目：

```sh
npx --yes skills@1.12.2 add danielfullsite/rowfox --skill rowfox --agent codex claude-code --copy -y
```

此命令仅复制技能文件，不安装 CLI；请先审查技能内容，再单独安装 Rowfox。

本地安装：`python -m pip install .`；可选 Excel 支持：`python -m pip install ".[xlsx]"`。可以按照客户端的文档复制 [Agent Skill](../skills/rowfox/SKILL.md)，不会自动修改客户端配置。

PASS 只适用于已声明的检查，不代表事实、来源、自然语言或整个报告正确。INVALID（2）必须停止并先解决输入问题。

[English README](../README.md) · [Contract](contract.md)

0.2 新增：[本地 CSV Playground](playground.html)（下载 HTML 后打开）、分组汇总核对和可重跑的交付回执。即使总额一致，也能发现不同组之间的金额错误。

**0.3：** 支持明确批准的单元格修改（其他内容必须保持一致）、嵌套 JSON
断言、文件规则及 JUnit 输出。可显式安装项目级技能：
`rowfox install-skill --client codex --project .`
（或 `--client claude`）。[契约示例与限制](deliverables.md)。
[公开 NOAA 基准](../lab/REAL_WORLD.md)：在真实历史数据上构造 18 个测试，
Rowfox 18/18，csv-diff 13/18，自定义 pandas 验证器 18/18；
不是实际 AI 错误率的统计。

## Rowfox gate

按唯一键核对大型 CSV 或 TSV 文件。[安装及限制](gate.md) · [性能测试](../lab/SCALE.md)

```sh
python -m rowfox gate examples/source.csv examples/equivalent.csv --key id --numeric amount --json
```
