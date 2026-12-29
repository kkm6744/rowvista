# RowVista

**给每天导出的表格留一份可追溯的历史。查哪天变了、哪一格变了，还能恢复旧表。**

[试用中文交互报告](https://kkm6744.github.io/rowvista/?lang=zh) · [下载单文件版](https://github.com/kkm6744/rowvista/releases/latest/download/rowvista.pyz) · [下载完整示例包](https://github.com/kkm6744/rowvista/releases/latest/download/RowVista-starter.zip) · [English](README.md)

假设每天都有一份新的库存表。货物批次在不同地点重复出现，导出顺序也经常变。选中 `site` 和 `lot` 作为联合主键，就能区分两条批次相同的记录。可以忽略盘点时间，给价格设定容差，再查真正需要处理的库存变化。

**[为什么表里多了 18 行，却少了 13 条旧记录？](https://kkm6744.github.io/rowvista/csv-diff/zh.html)** 点开案例即可查看变动明细，也能下载两份样本和规则文件，在本机复现结果。

## 用鼠标比较两份文件

下载 `rowvista.pyz`。在下载目录打开终端，用带 SQLite 和 Tk 的 Python 3.10 或更高版本启动。

```sh
python3 rowvista.pyz desktop --lang zh
```

Windows 可用 `py -3 rowvista.pyz desktop --lang zh`。没有 Tk 的环境可以直接使用下文的命令行功能。

![中文桌面选择窗口](media/desktop-zh.png)

1. 依次选择变更前、变更后的文件。支持带表头的 UTF-8 CSV、TSV 和它们的 gzip 压缩文件。Excel 工作簿请先导出为 UTF-8 CSV。
2. 在左侧选择唯一标识一行的列，可多选。主键为空或重复时会停止，提示有问题的记录位置。
3. 中间选择脱敏列，右侧选择忽略列。脱敏列仍参与比较，忽略列不计入本次差异。默认报告只导出统计与列名。勾选包含样本值后，才会出现具体的行和单元格。
4. 用新的文件名保存 HTML，点击打开报告。点上方卡片筛选增删改，点右侧列名定位字段，点一行看完整改动。

## 用示例体验 12 个版本

```sh
python3 rowvista.pyz demo nursery
```

打开 `nursery/report.html`，也可以[直接看这份样表](https://kkm6744.github.io/rowvista/?lang=zh)。哪一天的库存第一次删多了？点「首次超限」下的「删除」，就能看到 5 月 4 日到 5 日少了 20 条，规则只允许删 8 条。用左右两侧的箭头或键盘上的 `[` 和 `]` 跳到前后两次超限。同一天触发三项规则也只停一次。

![时间线与逐行核对](media/review.png)

## 保存自己的历史

下列命令在解压后的示例包目录运行。把 `examples` 下的路径和主键换成自己的即可。单文件版也能运行这些命令，需要自行准备输入表格和规则文件。

```sh
python3 rowvista.pyz snapshot stock.rv examples/before.csv --key site --key lot --label Monday
python3 rowvista.pyz snapshot stock.rv examples/after.csv --expect 1 --label Tuesday
python3 rowvista.pyz history stock.rv
python3 rowvista.pyz compare stock.rv 1 latest --policy examples/rules.json --html changes.html
python3 rowvista.pyz timeline stock.rv --last 12 --policy examples/rules.json --html history.html
python3 rowvista.pyz trace stock.rv --match site East --match lot 001 --mask bin --json lot.json
python3 rowvista.pyz audit stock.rv
python3 rowvista.pyz restore stock.rv 1 --out recovered.csv
```

- 第一次导入指定主键，以后沿用。`--expect 1` 要求当前最新版本仍是第 1 版，防止多人基于同一个旧版本提交。
- `compare` 可以向前或向后比较任意两版，`timeline` 展示最近 2 至 31 个版本的相邻变化。`trace` 按精确值追踪单条记录，包括删除后重新出现的情况。
- `audit` 检查历史中的计数、键值与版本区间。`restore` 写入一个新文件，按存储键排序。保留前导零与单元格文本，原始文件的行序、编码标记和字节布局可能不同。
- [规则示例](examples/rules.json)忽略 `counted`，对 `bin` 脱敏，价格绝对变化不超过 0.05 时不计入改动。示例的核对结果为新增、删除、修改、无变化各 1 行。
- 返回码 `0` 表示未超过规则上限，`1` 表示超限且报告已生成，`2` 表示输入或运行出错。未设置上限时，存在差异也会返回 `0`。

## 备份整个历史，试一次恢复

接着上面两次库存快照执行。备份包含所有版本的原始明文，请选用支持硬链接的本地文件系统，并放在只有自己能访问的目录。

```sh
python3 rowvista.pyz backup stock.rv --out archive.rv
python3 rowvista.pyz audit archive.rv
python3 rowvista.pyz restore archive.rv latest --out drill.csv
python3 rowvista.pyz diff examples/after.csv drill.csv --key site --key lot
```

最后一步的新增、删除和修改应当都是 0。备份以读取开始时已经提交的版本为准。其他人可以继续读取，写入方在提交时可能需要等待复制结束。复制完成后先释放原库，再校验副本。即使有人在复制期间创建了同名文件，命令也会停止并保留对方的文件。

## 使用前请留意

**历史文件保存原始明文。** 脱敏规则只在导出对应报告时生效。保管好历史库、报告和恢复文件。命令行默认每类显示 100 个样本，`--limit 0` 可以关闭行样本，表头与版本标签仍可见。`--events` 会另外导出全部有效行变化，不受样本上限影响。

工具在本地运行，临时表可能写入磁盘。请使用支持硬链接的本地文件系统。恢复文件保留原文，包括以等号等符号开头的内容。对来源不明的表格，请使用文本方式查看，避免让电子表格程序执行公式。

[详细用法](docs/guide.md) · [存储格式](docs/storage.md) · [性能复现](docs/benchmark.md) · [开发路线](ROADMAP.md) · [反馈问题](https://github.com/kkm6744/rowvista/issues/new/choose)

反馈时请仅提供虚构数据和去除敏感信息后的错误提示。
