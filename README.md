# COMP3014J · SafeHold 队列预算版

小组定稿算法位于 [algorithm.py](algorithm.py)。官方十个公开 practice 场景得分为 **125.73 / valid**，同场 A3 基线为 100。组员可下载并用浏览器打开[评测页面](practice/dashboard.html)，或查看[逐场原始指标](practice/results.json)。

## 算法

当服务链路变弱时，策略根据本设备的积压量、链路质量和小区负载估算继续驻留与切换后能传输的字节数。目标小区若能在扣除切换中断后处理更多积压，策略允许提前切换。若现有链路能在一个时间步内清空积压，策略要求目标提供更大的信号优势。无线链路进入停服区时采用原有的 6 dB 增益门槛。每台设备独立决策。

## 在本地复现

从本分支的项目根目录运行。Windows PowerShell 使用 Python 3.11。

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-lock.txt
.\.venv\Scripts\python.exe -m pip install -e .
.\.venv\Scripts\python.exe scripts/evaluate.py
```

macOS 或 Linux 使用下列命令。

```sh
python3.11 -m venv .venv
.venv/bin/python -m pip install -r requirements-lock.txt
.venv/bin/python -m pip install -e .
.venv/bin/python scripts/evaluate.py
```

每次运行会生成独立的 `results/run_.../` 目录，包含代码快照、配置、场景列表、`results.json` 和 `dashboard.html`。仓库中的 `src/handover_bench/` 和 `data/practice/` 来自课程官方包。评测代码及第三方许可见 [LICENSE](LICENSE) 和 [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md)。

## 报告与提交

报告中将 125.73 标为完整公开 practice 成绩。按时交付率为 93.18%，停服率为 0.6501%，切换尝试 192 次，无无线链路失败、切换失败或乒乓切换。全部公开场景均已用于开发观察，私有评测成绩待定。

定稿算法 SHA256 为 `963dbc0a9828ac74d9973da11c09deacc12802c8a6811ec8d303d29757a12f82`。正式提交时补齐算法顶部的 Brightspace 组号和学号，配套提交本版本的 `report.pdf`。Codex 辅助了规则实现、候选比较、合成场景实验及项目整理，小组需核对并在报告中披露。
