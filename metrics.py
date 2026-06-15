"""공통 데이터 로딩 · 지표 계산 모듈"""
import pandas as pd
import streamlit as st
from pathlib import Path

DATA_PATH = Path(__file__).parent / "data.parquet"

# 원천 raw 컬럼 (합산 가능한 절대값 지표)
RAW_METRICS = [
    "광고노출", "광고클릭", "광고비", "앱설치", "앱실행", "회원가입",
    "계좌개설", "첫거래", "반복사용", "자동이체설정", "추천완료",
]

# 퍼널 순서 (유입 → 확장)
FUNNEL = [
    "광고노출", "광고클릭", "앱설치", "앱실행", "회원가입",
    "계좌개설", "첫거래", "반복사용", "자동이체설정", "추천완료",
]

DIMENSIONS = {
    "channel": "채널",
    "ad_group": "타겟팅",
    "campaign_objective": "캠페인 목표",
    "creative_format": "소재 포맷",
}


@st.cache_data
def load_data() -> pd.DataFrame:
    df = pd.read_parquet(DATA_PATH)
    df["date"] = pd.to_datetime(df["date"])
    df["month"] = df["date"].dt.to_period("M").astype(str)
    return df


def aggregate(df: pd.DataFrame, group_cols=None) -> pd.DataFrame:
    """raw 지표 합산 후 파생 효율·전환 지표 계산"""
    if group_cols:
        g = df.groupby(group_cols, as_index=False)[RAW_METRICS].sum()
    else:
        g = df[RAW_METRICS].sum().to_frame().T

    eps = 1e-9
    # 효율 지표
    g["CPM"] = g["광고비"] / (g["광고노출"] + eps) * 1000
    g["CPC"] = g["광고비"] / (g["광고클릭"] + eps)
    g["CTR"] = g["광고클릭"] / (g["광고노출"] + eps)
    g["CPA_앱설치"] = g["광고비"] / (g["앱설치"] + eps)
    g["CPA_회원가입"] = g["광고비"] / (g["회원가입"] + eps)
    g["CPA_계좌개설"] = g["광고비"] / (g["계좌개설"] + eps)
    g["CPA_첫거래"] = g["광고비"] / (g["첫거래"] + eps)
    g["CPA_반복사용"] = g["광고비"] / (g["반복사용"] + eps)
    # 전환 지표
    g["CVR_설치"] = g["앱설치"] / (g["광고클릭"] + eps)
    g["CVR_가입"] = g["회원가입"] / (g["앱설치"] + eps)
    g["CVR_계좌"] = g["계좌개설"] / (g["회원가입"] + eps)
    g["CVR_첫거래"] = g["첫거래"] / (g["계좌개설"] + eps)
    g["CVR_반복"] = g["반복사용"] / (g["첫거래"] + eps)
    return g


# KPI 카드용 핵심 지표 (라벨, 컬럼, 포맷, 증가가 나쁜지 여부)
KPI_SPEC = [
    ("광고비", "광고비", "currency", True),
    ("광고노출", "광고노출", "int", False),
    ("CPM", "CPM", "won", True),
    ("반복사용", "반복사용", "int", False),
    ("CPA_반복사용", "CPA_반복사용", "won", True),
    ("CTR", "CTR", "pct", False),
]

# 비교 지표 그룹
EFFICIENCY_METRICS = ["CPM", "CPC", "CTR", "CPA_앱설치", "CPA_회원가입",
                      "CPA_계좌개설", "CPA_첫거래", "CPA_반복사용"]
CONVERSION_METRICS = ["CVR_설치", "CVR_가입", "CVR_계좌", "CVR_첫거래", "CVR_반복"]


def fmt(value, kind):
    if pd.isna(value):
        return "-"
    if kind == "currency":
        return f"{value/1e8:,.1f}억"
    if kind == "won":
        return f"{value:,.0f}원"
    if kind == "int":
        return f"{value:,.0f}"
    if kind == "pct":
        return f"{value*100:,.2f}%"
    if kind == "x":
        return f"{value:,.2f}"
    return f"{value:,.2f}"


def pct_change(new, old):
    if old in (0, None) or pd.isna(old):
        return None
    return (new - old) / old
