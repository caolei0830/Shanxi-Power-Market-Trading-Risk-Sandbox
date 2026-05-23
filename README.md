# ⚡ 山西电力现货市场交易与风险管理沙盒

**Shanxi Power Market Trading & Risk Sandbox**

> 面向中国山西电力现货试点的高保真量化模拟终端 · 新能源渗透率 · 负电价 · 独立储能套利 · 风险度量

[![Python](https://img.shields.io/badge/Python-3.9%2B-1E3A8A?style=flat-square&logo=python&logoColor=white)](https://www.python.org/)
[![Streamlit](https://img.shields.io/badge/Streamlit-1.32%2B-FF4B4B?style=flat-square&logo=streamlit&logoColor=white)](https://streamlit.io/)
[![License](https://img.shields.io/badge/License-MIT-F8FAFC?style=flat-square)](LICENSE)

---

## 项目简介

**山西电力现货市场交易与风险管理沙盒（Shanxi Power Market Trading & Risk Sandbox）** 是一款面向能源电力量化交易场景的可交互 Web 模拟平台。项目专门针对中国 **山西电力现货市场试点** 在 **高比例新能源渗透（High Renewable Penetration）** 背景下，午间频繁出现 **负电价（Negative Pricing）** 的真实物理约束与商业痛点而设计。

在山西现货运行实践中，光伏大发时段（典型 11:00–14:00）系统净负荷快速下行，叠加 **火电深调峰约束（Minimum Stable Generation, MSG）** 与消纳压力，节点边际电价（LMP）频繁下探至零价以下；晚高峰（18:00–21:00）则因供需偏紧出现显著 **稀缺溢价（Scarcity Premium）**。本沙盒以 **金融终端（Financial Terminal）** 交互范式，将上述市场机制封装为可参数化、可回测、可可视化的量化研究工具。

---

## 核心功能 · Core Features

### 1. 统调负荷与光伏出力模拟 — 鸭子曲线（Duck Curve）

- 复现 24 小时 **全省统调负荷（Provincial System Load）** 的典型 **鸭子曲线（Duck Curve）** 形态
- 模拟正午光伏大发导致的 **电力供需"大挤压（Midday Supply Squeeze）"**
- 输出统调负荷、光伏出力及净负荷（Net Load）三条时序曲线，支撑出清定价输入

### 2. 节点边际电价（LMP）定价引擎

- 基于净负荷与新能源渗透率，模拟 **现货节点边际电价（Locational Marginal Price, LMP）** 出清逻辑
- 嵌入 **火电深调峰约束（Minimum Stable Generation）** 对系统边际成本下限的抬升效应
- 支持 **限价机制（Price Cap / Price Floor）**：`-100 ~ 1,500` 元/MWh
- 在 11:00–14:00 窗口根据渗透率动态生成 **负电价信号（Negative Price Signal）**

### 3. 独立储能资产（BESS）套利算法

- 模拟 **独立储能（Battery Energy Storage System, BESS）** 在现货环境下的充放电决策
- 策略逻辑：**负电价 / 午间低价充电 → 晚高峰高价放电（Buy Low, Sell High）**
- 考虑 **功率约束（MW）** 与 **能量约束（MWh）**，SOC 逐小时滚动更新
- 映射 **日前（Day-Ahead, DA）** 与 **实时（Real-Time, RT）** 双轨结算框架下的 **"日前锁定、实时偏差结算"** 套利路径

### 4. 量化风险指标看板

- **日套利收益（Daily Arbitrage P&L）**：独立储能当日预计总收益
- **最大回撤（Maximum Drawdown）**：累计收益曲线的峰值至谷底最大跌幅
- **风险价值（Value at Risk, VaR @ 95%）**：小时级收益分布 5% 分位数左尾估计
- 配套 Plotly 交互图表：LMP 柱状图、充放电功率、SOC 与累计收益曲线

---

## 技术栈 · Tech Stack

| 层级 | 技术 | 说明 |
|------|------|------|
| **前端框架** | [Streamlit](https://streamlit.io/) | 宽屏布局 Web 应用，金融终端风格 UI |
| **数据处理** | Python · [Pandas](https://pandas.pydata.org/) · [NumPy](https://numpy.org/) | 时序模拟、矩阵运算、指标聚合 |
| **可视化** | [Plotly](https://plotly.com/python/) | 动态交互图表，正负电价色彩编码 |
| **主题配置** | `.streamlit/config.toml` | 明亮主题 · 科技深蓝主色 `#1E3A8A` |

---

## 核心量化逻辑与公式

### 双轨结算框架（Dual-Settlement Framework）

国内电力现货市场普遍采用 **日前市场（Day-Ahead Market）** 与 **实时市场（Real-Time Market）** 双轨并行、偏差结算的机制。市场主体在日前阶段锁定电量与价格，实时阶段按实际偏差量进行结算：

$$
\text{总收益} = \underbrace{Q^{\text{DA}} \times P^{\text{DA}}}_{\text{日前锁定收益}} + \underbrace{\left(Q^{\text{RT}} - Q^{\text{DA}}\right) \times P^{\text{RT}}}_{\text{实时偏差结算（RT Deviation Settlement）}}
$$

其中：

| 符号 | 含义 |
|------|------|
| $Q^{\text{DA}}$ | 日前出清电量（Day-Ahead Cleared Volume, MWh） |
| $P^{\text{DA}}$ | 日前出清价格（Day-Ahead Clearing Price, 元/MWh） |
| $Q^{\text{RT}}$ | 实时实际电量（Real-Time Actual Volume, MWh） |
| $P^{\text{RT}}$ | 实时出清价格（Real-Time Clearing Price, 元/MWh） |

### 独立储能小时套利收益

在本沙盒的简化模型中，独立储能第 $t$ 小时套利收益近似为：

$$
\pi_t = P_t^{\text{LMP}} \cdot \left( Q_t^{\text{dis}} - Q_t^{\text{ch}} \right)
$$

$$
\text{日总收益} = \sum_{t=1}^{24} \pi_t
$$

### 风险度量

- **最大回撤（Maximum Drawdown）**：

$$
\text{MDD} = \max_{\tau \in [1,T]} \left( \max_{s \leq \tau} \text{CumP\&L}_s - \text{CumP\&L}_\tau \right)
$$

- **风险价值（VaR @ 95%）**：取小时收益序列 $\{\pi_t\}$ 的 5% 分位数作为左尾风险估计

---

## 项目结构

```
shanxi_power_sandbox/
├── app.py                    # 主应用：市场模拟 · 储能套利 · 风险看板
├── requirements.txt          # Python 依赖
├── README.md                 # 项目文档
└── .streamlit/
    ├── config.toml           # Streamlit 主题与服务器配置
    └── credentials.toml      # 本地凭证（可选）
```

---

## 快速开始 · Quick Start

### 环境要求

- Python 3.9+
- pip

### 1. 克隆项目

```bash
git clone https://github.com/<your-username>/shanxi_power_sandbox.git
cd shanxi_power_sandbox
```

### 2. 安装依赖

```bash
pip install -r requirements.txt
```

> 国内用户可使用清华镜像加速：
>
> ```bash
> pip install -r requirements.txt -i https://pypi.tuna.tsinghua.edu.cn/simple
> ```

### 3. 启动应用

```bash
streamlit run app.py
```

启动后在浏览器访问终端输出的本地地址（默认 `http://localhost:8501`）。

### 4. 参数调节

在侧边栏调整以下市场参数，点击 **「重新出清模拟」** 刷新结果：

| 参数 | 范围 | 说明 |
|------|------|------|
| 新能源渗透率 | 20% – 70% | 影响午间负电价深度 |
| 火电最小稳定出力 | 100 – 500 MW | 深调峰约束下限 |
| 储能装机 | 50 – 500 MW | 充放电功率上限 |
| 储能容量 | 100 – 2,000 MWh | 能量约束上限 |

---

## 界面预览

> 明亮主题 · 科技深蓝主色 · 宽屏双列图表 · 实时风险指标卡

| 模块 | 描述 |
|------|------|
| 功率曲线 | 统调负荷 / 光伏出力 / 净负荷 Duck Curve |
| LMP 出清 | 24h 现货价格柱状图，正负电价色彩区分 |
| 储能状态 | 充放电功率 · SOC · 累计套利收益 |
| 风险看板 | P&L · Drawdown · VaR(95%) |

---

## 免责声明 · Disclaimer

> **本模型仅用于学术研究、量化策略开发与教学演示目的，不构成任何形式的投资建议或实际交易申报依据。**

- 本项目中的 LMP 出清逻辑、储能套利策略及 VaR 估算均基于 **启发式简化模型（Heuristic Simplification）**，未对接山西电力交易中心真实出清引擎
- 模拟结果 **不代表** 任何实际市场报价、成交或结算结果
- 实际交易请严格遵循 **山西电力现货市场** 现行规则及交易中心发布的技术规范
- 使用者因参考本模型做出的任何决策，风险自负

---

## 作者与贡献

欢迎提交 Issue 与 Pull Request，共同完善山西现货量化研究工具链。

**Built with ⚡ for China's Energy Transition**
