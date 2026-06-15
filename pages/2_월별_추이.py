"""월별 추이 + 증감 페이지"""
import streamlit as st
import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots
from metrics import (
    load_data, aggregate, DIMENSIONS, EFFICIENCY_METRICS,
    CONVERSION_METRICS, RAW_METRICS, fmt,
)

st.set_page_config(page_title="월별 추이", page_icon="📈", layout="wide")

PRIMARY = "#378ADD"
DANGER = "#E24B4A"
GOOD = "#1D9E75"

df = load_data()

st.title("📈 월별 추이 + 증감")
st.caption("전체 기간(2025년)의 월별 흐름과 전월 대비 증감률을 함께 봅니다.")

# ── 사이드바 필터 ──────────────────────────────────────────
st.sidebar.header("필터")
sel = {}
for col, label in DIMENSIONS.items():
    opts = sorted(df[col].unique().tolist())
    sel[col] = st.sidebar.multiselect(label, opts, default=opts)

mask = pd.Series(True, index=df.index)
for col, chosen in sel.items():
    mask &= df[col].isin(chosen)
fdf = df[mask].copy()
if fdf.empty:
    st.error("선택한 조건에 해당하는 데이터가 없습니다.")
    st.stop()

# ── 월별 집계 ──────────────────────────────────────────────
monthly = aggregate(fdf, ["month"]).sort_values("month").reset_index(drop=True)

ALL_METRICS = RAW_METRICS + EFFICIENCY_METRICS + CONVERSION_METRICS

# ── 지표 선택 ──────────────────────────────────────────────
c1, c2 = st.columns([2, 1])
metric = c1.selectbox("지표 선택", ALL_METRICS,
                      index=ALL_METRICS.index("CPA_반복사용"))
is_pct = metric.startswith("CVR") or metric == "CTR"

monthly["전월대비(%)"] = monthly[metric].pct_change() * 100

# ── 추이 + 증감 콤보 차트 ──────────────────────────────────
fig = make_subplots(specs=[[{"secondary_y": True}]])
yvals = monthly[metric] * (100 if is_pct else 1)
fig.add_bar(x=monthly["month"], y=monthly["전월대비(%)"], name="전월대비 증감률(%)",
            marker_color=monthly["전월대비(%)"].apply(
                lambda v: DANGER if v and v > 0 else GOOD),
            opacity=0.35, secondary_y=True)
fig.add_scatter(x=monthly["month"], y=yvals, name=metric, mode="lines+markers",
                line=dict(color=PRIMARY, width=3), marker=dict(size=8),
                secondary_y=False)
st.markdown(f"**{metric} 월별 추이 & 전월대비 증감**")
fig.update_layout(height=470,
                  legend=dict(orientation="h", yanchor="bottom", y=1.04, x=0,
                              bgcolor="rgba(0,0,0,0)"),
                  margin=dict(t=60, b=40))
fig.update_yaxes(title_text=metric + (" (%)" if is_pct else ""), secondary_y=False)
fig.update_yaxes(title_text="전월대비 증감률(%)", secondary_y=True, showgrid=False)
st.plotly_chart(fig, use_container_width=True)

# ── 요약 카드 (최대/최소/평균/최근 증감) ──────────────────
mx = monthly.loc[monthly[metric].idxmax()]
mn = monthly.loc[monthly[metric].idxmin()]
k1, k2, k3, k4 = st.columns(4)
kind = "pct" if is_pct else ("won" if metric.startswith(("CP", "CPM")) else
                             ("currency" if metric == "광고비" else "int"))
k1.metric("최고치", f"{mx['month']}", fmt(mx[metric], kind))
k2.metric("최저치", f"{mn['month']}", fmt(mn[metric], kind))
k3.metric("연 평균", fmt(monthly[metric].mean(), kind))
last_chg = monthly["전월대비(%)"].iloc[-1]
k4.metric("최근월 전월대비", f"{last_chg:+.1f}%" if pd.notna(last_chg) else "-")

st.divider()

# ── 차원별 월별 추이 (멀티라인) ───────────────────────────
st.subheader("차원별 월별 추이")
dim = st.selectbox("분석 차원", list(DIMENSIONS.keys()),
                   format_func=lambda c: DIMENSIONS[c])
dim_metric = st.selectbox("지표", ALL_METRICS,
                          index=ALL_METRICS.index(metric), key="dim_metric")
dim_is_pct = dim_metric.startswith("CVR") or dim_metric == "CTR"

dim_monthly = aggregate(fdf, ["month", dim]).sort_values("month")
pivot = dim_monthly.pivot(index="month", columns=dim, values=dim_metric)

palette = ["#378ADD", "#E24B4A", "#1D9E75", "#BA7517", "#7F77DD", "#D4537E"]
fig2 = go.Figure()
for i, c in enumerate(pivot.columns):
    fig2.add_scatter(x=pivot.index, y=pivot[c] * (100 if dim_is_pct else 1),
                     name=str(c), mode="lines+markers",
                     line=dict(color=palette[i % len(palette)], width=2.5))
st.markdown(f"**{DIMENSIONS[dim]}별 {dim_metric} 월별 추이**")
fig2.update_layout(height=450,
                   legend=dict(orientation="h", yanchor="bottom", y=1.04, x=0,
                               bgcolor="rgba(0,0,0,0)"),
                   margin=dict(t=60, b=40))
st.plotly_chart(fig2, use_container_width=True)

st.divider()

# ── 전체 월별 표 + 증감 + 다운로드 ────────────────────────
st.subheader("월별 상세 데이터 & 증감")
table = monthly.copy()
display_cols = ["month"] + ALL_METRICS
table = table[display_cols].round(4)
# 전월대비 증감률 컬럼 일괄 추가
chg_tbl = monthly[["month"]].copy()
for m in ALL_METRICS:
    chg_tbl[m + "_증감%"] = (monthly[m].pct_change() * 100).round(2)

view = st.radio("표 보기", ["지표값", "전월대비 증감률(%)"], horizontal=True)
shown = table if view == "지표값" else chg_tbl
st.dataframe(shown, use_container_width=True, hide_index=True)

dl1, dl2 = st.columns(2)
dl1.download_button(
    "⬇️ 월별 지표값 다운로드 (CSV)",
    table.to_csv(index=False).encode("utf-8-sig"),
    file_name="월별_지표값.csv", mime="text/csv",
)
dl2.download_button(
    "⬇️ 월별 증감률 다운로드 (CSV)",
    chg_tbl.to_csv(index=False).encode("utf-8-sig"),
    file_name="월별_증감률.csv", mime="text/csv",
)
