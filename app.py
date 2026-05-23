"""
山西电力现货市场 — 交易与风险管理模拟终端
独立储能套利 · 节点边际电价(LMP) · 风险指标
"""

import numpy as np
import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots
import streamlit as st

# 与 .streamlit/config.toml 主题色保持一致
THEME = {
    "primary": "#1E3A8A",
    "bg": "#FFFFFF",
    "secondary_bg": "#F8FAFC",
    "text": "#0F172A",
    "muted": "#64748B",
    "border": "#E2E8F0",
    "accent_orange": "#EA580C",
    "accent_green": "#059669",
    "accent_red": "#DC2626",
    "accent_blue": "#3B82F6",
    "accent_indigo": "#6366F1",
}

# ─────────────────────────────────────────────
# 页面配置
# ─────────────────────────────────────────────
st.set_page_config(
    page_title="山西电力现货 · 量化交易终端",
    page_icon="⚡",
    layout="wide",
    initial_sidebar_state="expanded",
)

CUSTOM_CSS = f"""
<style>
    .stApp {{
        background: {THEME["bg"]};
        color: {THEME["text"]};
    }}
    [data-testid="stSidebar"] {{
        background: {THEME["secondary_bg"]};
        border-right: 1px solid {THEME["border"]};
    }}
    [data-testid="stSidebar"] .stMarkdown h1,
    [data-testid="stSidebar"] .stMarkdown h2,
    [data-testid="stSidebar"] .stMarkdown h3 {{
        color: {THEME["primary"]};
        font-family: 'SF Pro Display', system-ui, sans-serif;
    }}
    h1, h2, h3, h4 {{
        color: {THEME["text"]} !important;
        font-family: 'SF Pro Display', system-ui, sans-serif;
    }}
    p, .stCaption, [data-testid="stMarkdownContainer"] {{
        color: {THEME["text"]};
    }}
    .terminal-header {{
        background: linear-gradient(90deg, #1E3A8A12, #3B82F612);
        border: 1px solid {THEME["border"]};
        border-left: 4px solid {THEME["primary"]};
        border-radius: 8px;
        padding: 16px 24px;
        margin-bottom: 20px;
        box-shadow: 0 1px 3px rgba(15, 23, 42, 0.06);
    }}
    .terminal-header h1 {{
        margin: 0;
        font-size: 1.6rem;
        color: {THEME["primary"]} !important;
    }}
    .terminal-header p {{
        margin: 4px 0 0;
        color: {THEME["muted"]};
        font-size: 0.85rem;
    }}
    div[data-testid="stMetric"] {{
        background: {THEME["secondary_bg"]};
        border: 1px solid {THEME["border"]};
        border-radius: 8px;
        padding: 12px 16px;
        box-shadow: 0 1px 2px rgba(15, 23, 42, 0.04);
    }}
    div[data-testid="stMetric"] label {{
        color: {THEME["muted"]} !important;
    }}
    div[data-testid="stMetric"] [data-testid="stMetricValue"] {{
        color: {THEME["primary"]} !important;
    }}
    .stDataFrame {{
        border: 1px solid {THEME["border"]};
        border-radius: 8px;
    }}
    [data-testid="stExpander"] {{
        background: {THEME["bg"]};
        border: 1px solid {THEME["border"]};
        border-radius: 8px;
    }}
</style>
"""
st.markdown(CUSTOM_CSS, unsafe_allow_html=True)

st.markdown(
    """
    <div class="terminal-header">
        <h1>⚡ 山西电力现货市场 · 量化交易与风险管理终端</h1>
        <p>Shanxi Spot Market Simulator &nbsp;|&nbsp; 日前出清价格 · 实时偏差结算 · 独立储能套利 · 火电深调峰约束</p>
    </div>
    """,
    unsafe_allow_html=True,
)

# ─────────────────────────────────────────────
# 侧边栏：市场参数
# ─────────────────────────────────────────────
with st.sidebar:
    st.markdown("## 📊 市场参数调节")
    st.markdown("---")

    renewable_penetration = st.slider(
        "新能源渗透率 (%)",
        min_value=20,
        max_value=70,
        value=45,
        step=5,
        help="风光装机占全省最大负荷比例，影响午间负电价深度与持续时间",
    )

    thermal_min_mw = st.slider(
        "火电最小稳定出力边界 (MW)",
        min_value=100,
        max_value=500,
        value=280,
        step=20,
        help="深调峰约束下火电机组最小技术出力，抬高系统边际成本下限",
    )

    storage_mw = st.slider(
        "储能装机容量 (MW)",
        min_value=50,
        max_value=500,
        value=200,
        step=50,
    )

    storage_mwh = st.slider(
        "储能时长 (MWh)",
        min_value=100,
        max_value=2000,
        value=400,
        step=100,
        help="额定能量容量 = 装机 × 时长系数；此处直接调节 MWh 上限",
    )

    st.markdown("---")
    st.markdown("**限价区间**")
    st.caption("现货出清价格：-100 ~ 1,500 元/MWh")
    st.markdown("**套利窗口**")
    st.caption("充电：负电价 / 午间低价 &nbsp;|&nbsp; 放电：18:00–21:00 晚高峰")

    run_sim = st.button("🔄 重新出清模拟", type="primary", use_container_width=True)

# ─────────────────────────────────────────────
# 后端模拟引擎
# ─────────────────────────────────────────────

HOURS = np.arange(24)
HOUR_LABELS = [f"{h:02d}:00" for h in HOURS]
PRICE_FLOOR = -100.0
PRICE_CAP = 1500.0
PEAK_LOAD_MW = 32_000  # 全省统调负荷峰值（示意）


def _duck_curve_load() -> np.ndarray:
    """全省统调负荷 — 典型鸭子曲线形态（归一化后缩放）。"""
    profile = np.array(
        [
            0.62, 0.58, 0.55, 0.54, 0.56, 0.60,  # 00–05 夜间低谷
            0.68, 0.78, 0.88, 0.92, 0.90, 0.85,  # 06–11 早高峰爬升
            0.78, 0.72, 0.70, 0.72, 0.76, 0.82,  # 12–17 午间鸭腹
            0.95, 1.00, 0.98, 0.92, 0.85, 0.72,  # 18–23 晚高峰
        ]
    )
    return profile * PEAK_LOAD_MW


def _solar_output(penetration_pct: float) -> np.ndarray:
    """光伏出力曲线 — 正午峰值，渗透率决定装机等效出力。"""
    shape = np.array(
        [
            0.0, 0.0, 0.0, 0.0, 0.0, 0.02,
            0.15, 0.45, 0.75, 0.95, 1.00, 1.00,
            0.98, 0.90, 0.70, 0.40, 0.15, 0.03,
            0.0, 0.0, 0.0, 0.0, 0.0, 0.0,
        ]
    )
    max_solar_mw = PEAK_LOAD_MW * (penetration_pct / 100.0) * 0.85
    return shape * max_solar_mw


def simulate_lmp(
    load_mw: np.ndarray,
    solar_mw: np.ndarray,
    penetration_pct: float,
    thermal_min_mw: float,
) -> np.ndarray:
    """
    节点边际电价 (LMP) 简化出清模型：
    - 净负荷 = 统调负荷 − 光伏
    - 午间新能源大发 → 边际机组报价下探 → 负电价
    - 晚高峰稀缺 → 价格飙升
    - 火电深调峰约束抬高价格地板
    """
    net_load = load_mw - solar_mw
    net_norm = (net_load - net_load.min()) / (net_load.max() - net_load.min() + 1e-6)

    base = 180.0 + net_norm * 420.0
    thermal_floor = thermal_min_mw / 500.0 * 80.0
    lmp = base + thermal_floor

    # 午间 11:00–14:00 新能源消纳压力 → 负电价
    midday_mask = (HOURS >= 11) & (HOURS <= 14)
    solar_surplus = np.maximum(solar_mw - load_mw * 0.35, 0.0)
    penetration_factor = penetration_pct / 45.0
    midday_discount = (
        solar_surplus[midday_mask]
        / (solar_mw[midday_mask].max() + 1e-6)
        * penetration_factor
        * 380.0
    )
    lmp[midday_mask] -= midday_discount

    # 晚高峰 18:00–21:00 稀缺溢价
    peak_mask = (HOURS >= 18) & (HOURS <= 21)
    scarcity = (net_load[peak_mask] - net_load[midday_mask].mean()) / PEAK_LOAD_MW
    lmp[peak_mask] += 280.0 + scarcity * 520.0

    # 渗透率越高，午间负电价越深
    for h in range(11, 15):
        if solar_mw[h] > load_mw[h] * 0.25:
            extra_neg = (penetration_pct - 20) / 50.0 * 60.0
            lmp[h] -= extra_neg

    return np.clip(lmp, PRICE_FLOOR, PRICE_CAP)


def simulate_storage_arbitrage(
    lmp: np.ndarray,
    storage_mw: float,
    storage_mwh: float,
) -> dict:
    """
    独立储能套利策略：
    - 优先在负电价 / 低价时段充电（含 11–14 午间）
    - 在 18–21 晚高峰高电价放电
    - 受 MW 功率约束与 MWh 能量约束，SOC 逐小时滚动
    """
    n = len(lmp)
    charge_mw = np.zeros(n)
    discharge_mw = np.zeros(n)
    soc = np.zeros(n + 1)
    soc[0] = storage_mwh * 0.2  # 初始 SOC 20%
    soc_max = storage_mwh * 0.95
    soc_min = storage_mwh * 0.10

    for h in range(n):
        price = lmp[h]
        is_midday = 11 <= h <= 14
        is_evening_peak = 18 <= h <= 21

        if is_evening_peak and soc[h] > soc_min:
            power = min(storage_mw, soc[h] - soc_min)
            discharge_mw[h] = power
            soc[h + 1] = soc[h] - power
        elif (price < 0 or (is_midday and price < 120) or price < 50) and soc[h] < soc_max:
            power = min(storage_mw, soc_max - soc[h])
            charge_mw[h] = power
            soc[h + 1] = soc[h] + power
        else:
            soc[h + 1] = soc[h]

    hourly_pnl = discharge_mw * lmp - charge_mw * lmp
    cumulative_pnl = np.cumsum(hourly_pnl)

    total_profit = hourly_pnl.sum()
    running_max = np.maximum.accumulate(cumulative_pnl)
    drawdown_series = running_max - cumulative_pnl
    max_drawdown = drawdown_series.max() if len(drawdown_series) > 0 else 0.0

    # VaR (95%)：小时收益分布左尾
    if hourly_pnl.std() > 0:
        var_95 = np.percentile(hourly_pnl, 5)
    else:
        var_95 = 0.0

    status = np.where(
        discharge_mw > 0,
        "放电",
        np.where(charge_mw > 0, "充电", "待机"),
    )

    return {
        "charge_mw": charge_mw,
        "discharge_mw": discharge_mw,
        "soc": soc[:-1],
        "hourly_pnl": hourly_pnl,
        "cumulative_pnl": cumulative_pnl,
        "total_profit": total_profit,
        "max_drawdown": max_drawdown,
        "var_95": var_95,
        "status": status,
    }


def run_market_simulation(
    penetration_pct: float,
    thermal_min_mw: float,
    storage_mw: float,
    storage_mwh: float,
) -> dict:
    load = _duck_curve_load()
    solar = _solar_output(penetration_pct)
    lmp = simulate_lmp(load, solar, penetration_pct, thermal_min_mw)
    storage = simulate_storage_arbitrage(lmp, storage_mw, storage_mwh)

    df = pd.DataFrame(
        {
            "时段": HOUR_LABELS,
            "统调负荷_MW": load.round(0),
            "光伏出力_MW": solar.round(0),
            "净负荷_MW": (load - solar).round(0),
            "日前出清价格_元每MWh": lmp.round(2),
            "独立储能状态": storage["status"],
            "充电功率_MW": storage["charge_mw"].round(1),
            "放电功率_MW": storage["discharge_mw"].round(1),
            "SOC_MWh": storage["soc"].round(1),
            "小时套利收益_元": storage["hourly_pnl"].round(0),
        }
    )
    return {"load": load, "solar": solar, "lmp": lmp, "storage": storage, "df": df}


# ─────────────────────────────────────────────
# 执行模拟
# ─────────────────────────────────────────────
if "sim_result" not in st.session_state or run_sim:
    st.session_state.sim_result = run_market_simulation(
        renewable_penetration,
        thermal_min_mw,
        storage_mw,
        storage_mwh,
    )

result = st.session_state.sim_result
load, solar, lmp = result["load"], result["solar"], result["lmp"]
storage = result["storage"]
df = result["df"]

# ─────────────────────────────────────────────
# 图表：并排双列
# ─────────────────────────────────────────────
col_left, col_right = st.columns(2)

PLOT_LAYOUT = dict(
    paper_bgcolor=THEME["bg"],
    plot_bgcolor=THEME["secondary_bg"],
    font=dict(color=THEME["text"], size=11),
    margin=dict(l=50, r=30, t=50, b=50),
    legend=dict(bgcolor=THEME["bg"], bordercolor=THEME["border"]),
    xaxis=dict(gridcolor=THEME["border"], tickfont=dict(color=THEME["muted"])),
    yaxis=dict(gridcolor=THEME["border"], tickfont=dict(color=THEME["muted"])),
)

with col_left:
    st.markdown("#### 统调负荷 & 光伏出力（鸭子曲线）")
    fig_load = go.Figure()
    fig_load.add_trace(
        go.Scatter(
            x=HOUR_LABELS,
            y=load,
            name="统调负荷",
            line=dict(color=THEME["primary"], width=2.5),
            fill="tozeroy",
            fillcolor="rgba(30,58,138,0.10)",
        )
    )
    fig_load.add_trace(
        go.Scatter(
            x=HOUR_LABELS,
            y=solar,
            name="光伏出力",
            line=dict(color=THEME["accent_orange"], width=2.5),
            fill="tozeroy",
            fillcolor="rgba(234,88,12,0.12)",
        )
    )
    fig_load.add_trace(
        go.Scatter(
            x=HOUR_LABELS,
            y=load - solar,
            name="净负荷",
            line=dict(color=THEME["muted"], width=1.5, dash="dot"),
        )
    )
    fig_load.update_layout(
        **PLOT_LAYOUT,
        height=420,
        yaxis_title="功率 (MW)",
        title=dict(text="24h 全省功率曲线", font=dict(size=13)),
    )
    st.plotly_chart(fig_load, use_container_width=True)

with col_right:
    st.markdown("#### 现货节点边际电价 (LMP) — 24h 出清")
    colors = [
        THEME["accent_red"] if p < 0 else THEME["accent_green"] if p > 400 else THEME["primary"]
        for p in lmp
    ]
    fig_lmp = go.Figure()
    fig_lmp.add_trace(
        go.Bar(
            x=HOUR_LABELS,
            y=lmp,
            marker_color=colors,
            name="日前出清价格",
            text=[f"{p:.0f}" for p in lmp],
            textposition="outside",
            textfont=dict(size=8, color=THEME["muted"]),
        )
    )
    fig_lmp.add_hline(y=0, line_dash="dash", line_color=THEME["muted"], opacity=0.6)
    fig_lmp.add_shape(
        type="rect",
        xref="x",
        yref="paper",
        x0="11:00",
        x1="14:00",
        y0=0,
        y1=1,
        fillcolor=THEME["accent_orange"],
        opacity=0.15,
        line_width=0,
        layer="below",
    )
    fig_lmp.add_shape(
        type="rect",
        xref="x",
        yref="paper",
        x0="18:00",
        x1="21:00",
        y0=0,
        y1=1,
        fillcolor=THEME["accent_red"],
        opacity=0.10,
        line_width=0,
        layer="below",
    )
    fig_lmp.update_layout(
        **PLOT_LAYOUT,
        height=420,
        yaxis_title="元/MWh",
        title=dict(text="负电价(红) · 正电价(绿/蓝) | 阴影=午间/晚高峰", font=dict(size=13)),
        showlegend=False,
    )
    fig_lmp.update_yaxes(
        range=[max(PRICE_FLOOR - 20, lmp.min() - 30), min(PRICE_CAP + 50, lmp.max() + 80)],
        gridcolor=THEME["border"],
    )
    st.plotly_chart(fig_lmp, use_container_width=True)

# ─────────────────────────────────────────────
# 风险指标卡
# ─────────────────────────────────────────────
st.markdown("---")
st.markdown("#### 独立储能资产 · 当日套利与风险指标")

m1, m2, m3, m4 = st.columns(4)
m1.metric(
    "预计套利收益",
    f"¥ {storage['total_profit']:,.0f}",
    delta=f"{storage['total_profit'] / max(storage_mwh, 1):.1f} 元/MWh容量",
)
m2.metric("最大回撤 (Drawdown)", f"¥ {storage['max_drawdown']:,.0f}")
m3.metric("风险价值 VaR (95%)", f"¥ {storage['var_95']:,.0f}", help="单小时套利收益 5% 分位数左尾")
neg_hours = int((lmp < 0).sum())
m4.metric("负电价时段数", f"{neg_hours} h", delta="11:00–14:00 窗口")

m5, m6, m7 = st.columns(3)
m5.metric("新能源渗透率", f"{renewable_penetration} %")
m6.metric("储能装机 / 容量", f"{storage_mw} MW / {storage_mwh} MWh")
m7.metric("火电深调峰下限", f"{thermal_min_mw} MW")

# ─────────────────────────────────────────────
# 储能 SOC & 累计收益
# ─────────────────────────────────────────────
st.markdown("#### 独立储能充放电状态 & 实时偏差结算累计收益")
fig_soc = make_subplots(specs=[[{"secondary_y": True}]])

fig_soc.add_trace(
    go.Bar(
        x=HOUR_LABELS,
        y=storage["charge_mw"],
        name="充电功率",
        marker_color=THEME["primary"],
        opacity=0.75,
    ),
    secondary_y=False,
)
fig_soc.add_trace(
    go.Bar(
        x=HOUR_LABELS,
        y=-storage["discharge_mw"],
        name="放电功率",
        marker_color=THEME["accent_red"],
        opacity=0.75,
    ),
    secondary_y=False,
)
fig_soc.add_trace(
    go.Scatter(
        x=HOUR_LABELS,
        y=storage["soc"],
        name="SOC (MWh)",
        line=dict(color=THEME["accent_green"], width=2),
    ),
    secondary_y=True,
)
fig_soc.add_trace(
    go.Scatter(
        x=HOUR_LABELS,
        y=storage["cumulative_pnl"],
        name="累计套利收益 (元)",
        line=dict(color=THEME["accent_indigo"], width=2, dash="dash"),
    ),
    secondary_y=True,
)
fig_soc.update_layout(
    **PLOT_LAYOUT,
    height=360,
    barmode="overlay",
    title="充放电功率 · SOC · 累计收益",
    yaxis_title="功率 (MW)",
    yaxis2=dict(title="MWh / 元", gridcolor=THEME["border"], tickfont=dict(color=THEME["muted"])),
)
st.plotly_chart(fig_soc, use_container_width=True)

# ─────────────────────────────────────────────
# 出清明细表
# ─────────────────────────────────────────────
with st.expander("📋 24h 出清明细 & 实时偏差结算数据表", expanded=False):
    st.dataframe(
        df.style.map(
            lambda v: f"color: {THEME['accent_red']}" if isinstance(v, (int, float)) and v < 0 else "",
            subset=["日前出清价格_元每MWh", "小时套利收益_元"],
        ),
        use_container_width=True,
        height=400,
    )

st.caption(
    "免责声明：本终端为教学/研究用途的简化市场模型，"
    "LMP 出清、独立储能套利及 VaR 估算均基于启发式规则，"
    "不构成实际交易建议。实际申报请参考山西电力交易中心规则。"
)
