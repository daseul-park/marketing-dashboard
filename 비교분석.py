"""메인 페이지 — 기간 비교 분석 대시보드"""
import streamlit as st
import pandas as pd
import plotly.graph_objects as go
from datetime import date
from metrics import (
    load_data, aggregate, DIMENSIONS, KPI_SPEC, EFFICIENCY_METRICS,
    CONVERSION_METRICS, FUNNEL, fmt, pct_change,
)

st.set_page_config(page_title="마케팅 비교 분석", page_icon="📊", layout="wide")

PRIMARY = "#378ADD"
DANGER = "#E24B4A"
GOOD = "#1D9E75"

df = load_data()

st.title("📊 마케팅 비교 분석 대시보드")
st.caption("U2022535 박다슬 · 기간을 선택하면 두 달(시작월 vs 종료월)을 나란히 비교합니다.")

# ── 사이드바 필터 ──────────────────────────────────────────
st.sidebar.header("필터")

min_d, max_d = df["date"].min().date(), df["date"].max().date()
default_start, default_end = date(2025, 8, 1), date(2025, 9, 30)

period = st.sidebar.date_input(
    "기간 (필수)",
    value=(default_start, default_end),
    min_value=min_d, max_value=max_d,
    help="이 대시보드는 8~9월이 핵심 쟁점이라 초기값을 8/1~9/30으로 설정했습니다.",
)
if not isinstance(period, (tuple, list)) or len(period) != 2:
    st.warning("시작일과 종료일을 모두 선택하세요.")
    st.stop()
start, end = period

st.sidebar.divider()
st.sidebar.markdown("**세분화 필터** (선택)")
sel = {}
for col, label in DIMENSIONS.items():
    opts = sorted(df[col].unique().tolist())
    chosen = st.sidebar.multiselect(label, opts, default=opts)
    sel[col] = chosen

# ── 데이터 필터링 ──────────────────────────────────────────
mask = (df["date"].dt.date >= start) & (df["date"].dt.date <= end)
for col, chosen in sel.items():
    mask &= df[col].isin(chosen)
fdf = df[mask].copy()

if fdf.empty:
    st.error("선택한 조건에 해당하는 데이터가 없습니다.")
    st.stop()

months = sorted(fdf["month"].unique().tolist())
if len(months) < 2:
    st.info("비교하려면 서로 다른 두 달 이상이 포함된 기간을 선택하세요. (예: 8/1 ~ 9/30)")
    base_month = cmp_month = months[0]
else:
    c1, c2 = st.columns(2)
    base_month = c1.selectbox("비교 기준월 (이전)", months, index=0)
    cmp_month = c2.selectbox("대상월 (최근)", months, index=len(months) - 1)

base_df = fdf[fdf["month"] == base_month]
cmp_df = fdf[fdf["month"] == cmp_month]
base_agg = aggregate(base_df).iloc[0]
cmp_agg = aggregate(cmp_df).iloc[0]

# ── KPI 카드 ──────────────────────────────────────────────
st.subheader(f"핵심 지표 — {cmp_month} (vs {base_month})")
cols = st.columns(len(KPI_SPEC))
for col, (label, key, kind, bad_up) in zip(cols, KPI_SPEC):
    cur, prev = cmp_agg[key], base_agg[key]
    chg = pct_change(cur, prev)
    if chg is None:
        delta, dcolor = None, "off"
    else:
        delta = f"{chg*100:+.1f}%"
        # 증가가 나쁜 지표(비용)면 색 반전
        if bad_up:
            dcolor = "inverse"
        else:
            dcolor = "normal"
    col.metric(label, fmt(cur, kind), delta, delta_color=dcolor)

st.divider()

# ── 비교 지표 (효율 / 전환) ────────────────────────────────
st.subheader("비교 지표")
tab_eff, tab_cvr, tab_funnel = st.tabs(["효율 지표", "전환 지표", "퍼널 비교"])


def comparison_table(metric_list, kind_map):
    rows = []
    for m in metric_list:
        cur, prev = cmp_agg[m], base_agg[m]
        chg = pct_change(cur, prev)
        rows.append({
            "지표": m,
            base_month: cur if False else prev,
            cmp_month: cur,
            "증감률": chg,
        })
    out = pd.DataFrame(rows)
    return out


def bar_compare(metric_list, pct=False):
    fig = go.Figure()
    base_vals = [base_agg[m] * (100 if pct else 1) for m in metric_list]
    cmp_vals = [cmp_agg[m] * (100 if pct else 1) for m in metric_list]
    fig.add_bar(name=base_month, x=metric_list, y=base_vals, marker_color="#B5D4F4")
    fig.add_bar(name=cmp_month, x=metric_list, y=cmp_vals, marker_color=PRIMARY)
    fig.update_layout(
        barmode="group", height=400,
        legend=dict(orientation="h", yanchor="bottom", y=1.04, x=0,
                    bgcolor="rgba(0,0,0,0)"),
        margin=dict(t=70, b=40, l=10, r=10),
    )
    return fig


def detail_df(metric_list, pct=False):
    rows = []
    for m in metric_list:
        prev, cur = base_agg[m], cmp_agg[m]
        chg = pct_change(cur, prev)
        rows.append({
            "지표": m,
            f"{base_month}": round(prev, 4),
            f"{cmp_month}": round(cur, 4),
            "증감(절대)": round(cur - prev, 4),
            "증감률(%)": round(chg * 100, 2) if chg is not None else None,
        })
    return pd.DataFrame(rows)


with tab_eff:
    st.markdown(f"**효율 지표 비교** · {base_month} vs {cmp_month}")
    st.plotly_chart(bar_compare(EFFICIENCY_METRICS), use_container_width=True)
    eff_detail = detail_df(EFFICIENCY_METRICS)
    st.dataframe(eff_detail, use_container_width=True, hide_index=True)
    st.download_button(
        "⬇️ 효율 지표 비교 다운로드 (CSV)",
        eff_detail.to_csv(index=False).encode("utf-8-sig"),
        file_name=f"효율지표_{base_month}_vs_{cmp_month}.csv",
        mime="text/csv",
    )

with tab_cvr:
    st.markdown(f"**전환율 비교 (%)** · {base_month} vs {cmp_month}")
    st.plotly_chart(bar_compare(CONVERSION_METRICS, pct=True), use_container_width=True)
    cvr_detail = detail_df(CONVERSION_METRICS)
    st.dataframe(cvr_detail, use_container_width=True, hide_index=True)
    st.download_button(
        "⬇️ 전환 지표 비교 다운로드 (CSV)",
        cvr_detail.to_csv(index=False).encode("utf-8-sig"),
        file_name=f"전환지표_{base_month}_vs_{cmp_month}.csv",
        mime="text/csv",
    )

with tab_funnel:
    st.markdown(f"**퍼널 비교** · {base_month} vs {cmp_month}")
    fig = go.Figure()
    fig.add_funnel(name=base_month, y=FUNNEL, x=[base_agg[m] for m in FUNNEL],
                   marker_color="#B5D4F4")
    fig.add_funnel(name=cmp_month, y=FUNNEL, x=[cmp_agg[m] for m in FUNNEL],
                   marker_color=PRIMARY)
    fig.update_layout(height=480, margin=dict(t=60, b=20),
                      legend=dict(orientation="h", yanchor="bottom", y=1.04, x=0,
                                  bgcolor="rgba(0,0,0,0)"))
    st.plotly_chart(fig, use_container_width=True)
    funnel_detail = detail_df(FUNNEL)
    st.dataframe(funnel_detail, use_container_width=True, hide_index=True)
    st.download_button(
        "⬇️ 퍼널 비교 다운로드 (CSV)",
        funnel_detail.to_csv(index=False).encode("utf-8-sig"),
        file_name=f"퍼널_{base_month}_vs_{cmp_month}.csv",
        mime="text/csv",
    )

st.divider()

# ── 세분화 차원별 비교 ─────────────────────────────────────
st.subheader("세분화 차원별 비교")
st.caption("선택한 차원 기준으로 두 달의 지표를 나눠 봅니다.")

dc1, dc2 = st.columns([1, 1])
dim = dc1.selectbox("분석 차원", list(DIMENSIONS.keys()),
                    format_func=lambda c: DIMENSIONS[c])
metric_pool = EFFICIENCY_METRICS + CONVERSION_METRICS
metric = dc2.selectbox("지표", metric_pool, index=metric_pool.index("CPA_반복사용"))

base_g = aggregate(base_df, [dim])[[dim, metric]].rename(columns={metric: base_month})
cmp_g = aggregate(cmp_df, [dim])[[dim, metric]].rename(columns={metric: cmp_month})
merged = base_g.merge(cmp_g, on=dim, how="outer").fillna(0)
merged["증감률(%)"] = merged.apply(
    lambda r: round(pct_change(r[cmp_month], r[base_month]) * 100, 2)
    if pct_change(r[cmp_month], r[base_month]) is not None else None, axis=1)

is_pct = metric.startswith("CVR") or metric == "CTR"
scale = 100 if is_pct else 1
st.markdown(f"**{DIMENSIONS[dim]}별 {metric}** · {base_month} vs {cmp_month}")
fig = go.Figure()
fig.add_bar(name=base_month, x=merged[dim], y=merged[base_month] * scale, marker_color="#B5D4F4")
fig.add_bar(name=cmp_month, x=merged[dim], y=merged[cmp_month] * scale, marker_color=PRIMARY)
fig.update_layout(barmode="group", height=400,
                  legend=dict(orientation="h", yanchor="bottom", y=1.04, x=0,
                              bgcolor="rgba(0,0,0,0)"),
                  margin=dict(t=70, b=40))
st.plotly_chart(fig, use_container_width=True)

show = merged.copy()
show[base_month] = show[base_month].round(4)
show[cmp_month] = show[cmp_month].round(4)
st.dataframe(show, use_container_width=True, hide_index=True)
st.download_button(
    f"⬇️ {DIMENSIONS[dim]}별 {metric} 다운로드 (CSV)",
    show.to_csv(index=False).encode("utf-8-sig"),
    file_name=f"{DIMENSIONS[dim]}_{metric}_{base_month}_vs_{cmp_month}.csv",
    mime="text/csv",
)
