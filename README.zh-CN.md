# LoreSift

[English](README.md) · **简体中文**

面向 AI 智能体的本地笔记检索工具。将 LoreSift 指向 Markdown 文件夹或 Obsidian 库，便可通过命令行或 MCP 查询笔记，获取相关原文、相对路径、章节和行号。

LoreSift 使用 SQLite FTS5，支持中英文查询。检索和索引都在本机运行，无需大模型、API 密钥或独立数据库服务。

![LoreSift 架构图。Markdown 和 Obsidian 笔记进入本地检索，命中的片段与出处通过 CLI 或 MCP 返回。](docs/images/overview.png)

## 快速开始

请准备 Python 3.11 或更高版本（SQLite 需支持 FTS5），并安装 [uv](https://docs.astral.sh/uv/)。使用以下命令安装已发布的 v0.1.0。

```sh
uv tool install 'git+https://github.com/xiongxin1997/loresift.git@v0.1.0'
loresift --version
```

将 `/path/to/notes` 换成 Markdown 文件夹或 Obsidian 库的根目录，然后试一次检索。

```sh
loresift index "/path/to/notes"
loresift search "/path/to/notes" "发布检查清单"
```

首次搜索也会自动建索引，所以可以直接运行 `search`。添加 `--json` 可获得结构化的原文位置和完整的匹配内容块。

## 接入 Codex

```sh
codex mcp add loresift -- loresift serve "/path/to/notes"
```

开启新的 Codex 对话，让它用 `memory_explore` 在笔记库中查找一个主题。工具会返回相关片段及其路径、章节和行号，便于回到原文核对。

如果 Codex 找不到 `loresift`，先用 `uv tool dir --bin` 找到安装目录，再在注册命令中填写可执行文件的绝对路径。其他 MCP 客户端可使用文档中的 stdio 配置示例。[MCP 接入与工具参考（英文）](docs/mcp.md)

![MCP 查询图。智能体发起查询，LoreSift 返回命中的原文片段和定位信息。](docs/images/mcp-search.png)

## 索引如何工作

1. 将 Markdown 解析为内容块，保留每块的标题层级和行号。
2. 在 SQLite 中索引词项和相邻汉字组合。Obsidian 的双链文本、别名和标签也参与匹配。
3. 搜索时更新变动文件、清理失效记录，并按匹配程度返回相关片段。

![增量索引图。扫描笔记后，略过未变化的文件，刷新修改过的文件，并清理已删除文件对应的记录。](docs/images/incremental-index.png)

## 文档与发布

- [CLI 和索引参考（英文）](docs/cli.md)
- [MCP 接入与工具参考（英文）](docs/mcp.md)
- [贡献指南（英文）](CONTRIBUTING.md)
- [更新记录（英文）](CHANGELOG.md) · [GitHub 发布页](https://github.com/xiongxin1997/loresift/releases)
- [MIT 许可证](LICENSE)
