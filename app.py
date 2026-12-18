import os
import json
import re
from datetime import datetime
from typing import Any, Dict, List

import streamlit as st
import plotly.graph_objects as go
from openai import OpenAI

try:
    from tavily import TavilyClient
except ImportError:
    TavilyClient = None

# -----------------------------
# Page / theme
# -----------------------------
st.set_page_config(
    page_title="Global Economy AI | 국제경제 영향 분석기",
    page_icon="🌐",
    layout="wide",
    initial_sidebar_state="expanded",
)

NAVY = "#002B5B"
SLATE = "#64748B"
PALE = "#F1F5F9"

st.markdown(
    f"""
    <style>
      .stApp {{ background: #F7F9FC; }}
      [data-testid="stHeader"] {{ background: rgba(247,249,252,.9); }}
      .hero {{
        background: linear-gradient(115deg, {NAVY}, #174A78);
        padding: 1.35rem 1.6rem; border-radius: 16px; color: white;
        margin-bottom: 1rem;
      }}
      .hero h1 {{ color: white; margin: 0 0 .25rem 0; font-size: 2rem; }}
      .hero p {{ color: #DCE8F5; margin: 0; }}
      .section-card {{
        background: white; border: 1px solid #E2E8F0; border-radius: 14px;
        padding: 1rem 1.1rem; margin-bottom: .8rem;
      }}
      .muted {{ color: #64748B; font-size: .9rem; }}
      .metric-note {{ color: #64748B; font-size: .78rem; }}
      div[data-testid="stMetric"] {{
        background: white; border: 1px solid #E2E8F0; padding: .8rem;
        border-radius: 12px;
      }}
      .stButton > button[kind="primary"] {{
        background: {NAVY}; border-color: {NAVY};
      }}
    </style>
    """,
    unsafe_allow_html=True,
)

st.markdown(
    """
    <div class="hero">
      <h1>🌐 Global Economy AI</h1>
      <p>국제 사건이 한국 경제에 전달되는 경로를 인과관계 중심으로 분석합니다.</p>
    </div>
    """,
    unsafe_allow_html=True,
)

# -----------------------------
# Configuration
# -----------------------------
with st.sidebar:
    st.header("⚙️ 분석 설정")
    api_key = st.text_input(
        "OpenAI API Key",
        value=os.getenv("OPENAI_API_KEY", ""),
        type="password",
        help="환경변수 OPENAI_API_KEY 또는 아래 입력란에 입력하세요.",
    )
    model = st.selectbox("AI 모델", ["gpt-4o", "gpt-4o-mini"], index=0)
    tavily_key = st.text_input(
        "Tavily Search API Key (선택)",
        value=os.getenv("TAVILY_API_KEY", ""),
        type="password",
        help="입력하면 최신 뉴스·자료 검색을 시도합니다. 미입력 시 검색 없이 분석합니다.",
    )
    st.caption("분석 결과는 학습·탐색용 시나리오이며 투자 판단이나 공식 경제 전망이 아닙니다.")
    st.divider()
    st.markdown("**분석 항목**")
    st.markdown("- 영향 경로")
    st.markdown("- 기회·위험 시나리오")
    st.markdown("- 국가·산업 이해관계자")
    st.markdown("- 정부·기업 대응 전략")

# -----------------------------
# Helpers
# -----------------------------
def web_search(query: str, api_key_value: str, max_results: int = 5) -> List[Dict[str, str]]:
    """Optional real-time search through Tavily. Returns an empty list on failure."""
    if not api_key_value or TavilyClient is None:
        return []
    try:
        client = TavilyClient(api_key=api_key_value)
        response = client.search(
            query=f"{query} 한국 경제 영향 최신 뉴스 통계",
            topic="news",
            search_depth="advanced",
            max_results=max_results,
            include_answer=False,
        )
        results = []
        for item in response.get("results", []):
            results.append({
                "title": str(item.get("title", "")),
                "url": str(item.get("url", "")),
                "content": str(item.get("content", ""))[:1200],
                "published_date": str(item.get("published_date", "")),
            })
        return results
    except Exception as exc:
        st.warning(f"웹 검색을 완료하지 못했습니다: {exc}")
        return []


def build_prompt(event: str, evidence: List[Dict[str, str]]) -> str:
    evidence_text = json.dumps(evidence, ensure_ascii=False, indent=2)
    return f"""
당신은 국제경제와 한국 거시경제를 분석하는 교육용 분석가다.
사용자가 입력한 사건을 바탕으로 한국 경제에 전달되는 인과관계를 설명하라.

[분석 대상 사건]
{event}

[검색 근거 자료. 비어 있을 수 있음]
{evidence_text}

[작성 규칙]
1. 사실, 추정, 가정을 명확히 구분한다. 근거가 없으면 사실처럼 단정하지 않는다.
2. 시간 범위(단기 0~6개월, 중기 6~24개월)를 고려한다.
3. GDP·물가·환율 수치는 공식 전망이 아니라면 임의로 예측하지 않는다.
   차트용 수치는 '방향성 예시'로 제시하고 confidence를 low/medium/high 중 하나로 표시한다.
4. 각 영향 경로는 원인 → 중간 변수 → 한국 경제 결과 순서로 연결한다.
5. 긍정·부정 시나리오를 모두 제시하고 발생 조건을 적는다.
6. 정책 제안은 정부와 기업을 구분하고 실행 가능한 수준으로 쓴다.
7. 검색 자료가 제공되면 제목과 URL을 근거 카드에 연결하되, 자료가 말하지 않은 내용을 인용하지 않는다.
8. 한국어로 작성하고 고등학생도 이해할 수 있게 용어를 설명한다.

반드시 아래 JSON 구조만 출력한다. 마크다운 코드블록을 붙이지 않는다.
{{
  "summary": "핵심 요약 2~3문장",
  "event_type": "무역/에너지/금융/지정학/기타 중 하나",
  "time_horizon": "단기 및 중기 분석 범위",
  "impact_paths": [
    {{
      "step": 1,
      "cause": "국제 사건 또는 첫 변화",
      "variable": "변화하는 경제 변수",
      "korea_impact": "한국 경제에 전달되는 영향",
      "direction": "positive 또는 negative 또는 mixed",
      "explanation": "인과관계 설명"
    }}
  ],
  "scenarios": {{
    "opportunity": {{
      "title": "기회 시나리오",
      "conditions": ["조건 1", "조건 2"],
      "effects": ["효과 1", "효과 2"]
    }},
    "risk": {{
      "title": "위험 시나리오",
      "conditions": ["조건 1", "조건 2"],
      "effects": ["효과 1", "효과 2"]
    }}
  }},
  "stakeholders": [
    {{
      "name": "국가 또는 산업군",
      "position": "입장과 이해관계",
      "korea_channel": "한국 경제와 연결되는 지점"
    }}
  ],
  "policy": {{
    "government": ["대응 1", "대응 2"],
    "business": ["대응 1", "대응 2"]
  }},
  "indicators": [
    {{
      "name": "GDP 성장률",
      "unit": "%p",
      "baseline": 0.0,
      "low": -0.2,
      "high": 0.1,
      "direction": "negative",
      "confidence": "low",
      "note": "방향성 예시이며 공식 전망이 아님"
    }},
    {{
      "name": "소비자물가",
      "unit": "%p",
      "baseline": 0.0,
      "low": 0.1,
      "high": 0.3,
      "direction": "positive",
      "confidence": "low",
      "note": "방향성 예시이며 공식 전망이 아님"
    }},
    {{
      "name": "원/달러 환율",
      "unit": "원",
      "baseline": 0.0,
      "low": -10,
      "high": 20,
      "direction": "mixed",
      "confidence": "low",
      "note": "방향성 예시이며 공식 전망이 아님"
    }}
  ],
  "evidence": [
    {{
      "title": "자료 제목",
      "url": "https://...",
      "date": "게시일 또는 확인 불가",
      "why_relevant": "이 자료가 분석에 참고되는 이유"
    }}
  ],
  "limitations": ["분석의 한계 1", "분석의 한계 2"]
}}

impact_paths는 3~6개, stakeholders는 3~6개, 각 정책 목록은 2~4개로 작성한다.
indicators는 GDP 성장률, 소비자물가, 원/달러 환율을 포함한다.
검색 근거가 없는 경우 evidence는 빈 배열로 둔다.
"""


def call_analysis(client: OpenAI, model_name: str, event: str, evidence: List[Dict[str, str]]) -> Dict[str, Any]:
    response = client.chat.completions.create(
        model=model_name,
        response_format={"type": "json_object"},
        temperature=0.25,
        messages=[
            {
                "role": "system",
                "content": "너는 신중하고 근거 중심적인 국제경제 분석가다. 요청된 JSON 형식을 엄격히 지켜라.",
            },
            {"role": "user", "content": build_prompt(event, evidence)},
        ],
    )
    content = response.choices[0].message.content
    if not content:
        raise ValueError("AI 응답이 비어 있습니다.")
    return json.loads(content)


def safe_list(value: Any) -> List[Any]:
    return value if isinstance(value, list) else []


def render_mermaid(paths: List[Dict[str, Any]]) -> None:
    nodes = ["flowchart TD", 'A["국제 사건"]']
    previous = "A"
    for idx, item in enumerate(paths[:6], start=1):
        var_id = f"V{idx}"
        impact_id = f"K{idx}"
        variable = str(item.get("variable", "경제 변수")).replace('"', "'")
        impact = str(item.get("korea_impact", "한국 경제 영향")).replace('"', "'")
        cause = str(item.get("cause", "")).replace('"', "'")
        nodes.append(f'{var_id}["{variable}"]')
        nodes.append(f'{impact_id}["{impact}"]')
        nodes.append(f'{previous} -->|{cause[:48]}| {var_id}')
        nodes.append(f'{var_id} --> {impact_id}')
        previous = impact_id
    mermaid = "\n".join(nodes)
    html = f"""
    <div class="mermaid">{mermaid}</div>
    <script type="module">
      import mermaid from 'https://cdn.jsdelivr.net/npm/mermaid@10/dist/mermaid.esm.min.mjs';
      mermaid.initialize({{ startOnLoad: true, theme: 'neutral',
        themeVariables: {{ primaryColor: '#E8F0F8', primaryTextColor: '#002B5B',
        primaryBorderColor: '#52799F', lineColor: '#64748B' }} }});
    </script>
    """
    import streamlit.components.v1 as components
    components.html(html, height=max(300, 105 * min(len(paths), 6) + 100), scrolling=True)


def render_indicator_chart(indicators: List[Dict[str, Any]]) -> None:
    if not indicators:
        st.info("표시할 지표 데이터가 없습니다.")
        return

    names, lows, highs, mids, notes = [], [], [], [], []
    for item in indicators:
        try:
            low = float(item.get("low", 0))
            high = float(item.get("high", 0))
            baseline = float(item.get("baseline", 0))
        except (TypeError, ValueError):
            continue
        names.append(str(item.get("name", "지표")))
        lows.append(low)
        highs.append(high)
        mids.append((low + high) / 2)
        notes.append(str(item.get("unit", "")))

    if not names:
        st.info("차트로 변환할 수 있는 숫자 지표가 없습니다.")
        return

    fig = go.Figure()
    for i, name in enumerate(names):
        fig.add_trace(go.Bar(
            x=[highs[i] - lows[i]],
            y=[name],
            base=[lows[i]],
            orientation="h",
            name=name,
            hovertemplate=f"{name}<br>하한: %{{base:.2f}}<br>상한: %{{x:.2f}}<extra></extra>",
            marker=dict(color="#4D79A8"),
            showlegend=False,
        ))
        fig.add_trace(go.Scatter(
            x=[mids[i]], y=[name], mode="markers",
            marker=dict(color="#002B5B", size=10, symbol="diamond"),
            showlegend=False,
            hovertemplate=f"중간값(단순 참고): %{{x:.2f}}<extra></extra>",
        ))
    fig.update_layout(
        title="주요 경제 지표 영향 범위 (AI가 제시한 시나리오 값)",
        xaxis_title="기준 대비 변화량 (단위는 각 지표별 상이)",
        yaxis_title="",
        height=330,
        margin=dict(l=10, r=20, t=55, b=45),
        paper_bgcolor="white",
        plot_bgcolor="white",
        font=dict(color="#334155"),
    )
    st.plotly_chart(fig, use_container_width=True)
    st.caption("주의: 서로 단위가 다른 지표를 한 축에 표시한 개략적 범위입니다. 공식 통계나 확정 전망이 아닙니다.")


# -----------------------------
# Input
# -----------------------------
with st.form("event_form"):
    event = st.text_area(
        "분석할 국제 사건을 입력하세요",
        placeholder='예: 미국이 중국산 전기차에 대한 관세를 크게 인상하면 한국 경제에는 어떤 영향이 있을까?',
        height=90,
    )
    c1, c2 = st.columns([1, 5])
    submitted = c1.form_submit_button("분석 시작", type="primary", use_container_width=True)
    c2.caption("예시: 국제 유가 급등 / 미국 기준금리 인하 / 주요국 공급망 규제 강화")

if "analysis_result" not in st.session_state:
    st.session_state.analysis_result = None
if "last_event" not in st.session_state:
    st.session_state.last_event = ""

if submitted:
    if not event.strip():
        st.error("먼저 분석할 국제 사건을 입력해 주세요.")
    elif not api_key:
        st.error("OpenAI API Key를 입력하거나 OPENAI_API_KEY 환경변수를 설정해 주세요.")
    else:
        with st.spinner("관련 자료를 확인하고 한국 경제에 미치는 영향을 분석하고 있습니다..."):
            try:
                evidence = web_search(event.strip(), tavily_key)
                client = OpenAI(api_key=api_key)
                result = call_analysis(client, model, event.strip(), evidence)
                st.session_state.analysis_result = result
                st.session_state.last_event = event.strip()
                st.session_state.search_results = evidence
            except Exception as exc:
                st.error(f"분석 중 오류가 발생했습니다: {exc}")

# -----------------------------
# Results
# -----------------------------
result = st.session_state.analysis_result
if result:
    st.divider()
    st.subheader("📌 분석 개요")
    st.markdown(f"**분석 사건:** {st.session_state.last_event}")
    st.write(result.get("summary", "요약이 없습니다."))
    st.caption(f"분석 범위: {result.get('time_horizon', '단기 및 중기')} · 사건 유형: {result.get('event_type', '기타')}")

    paths = safe_list(result.get("impact_paths"))
    left, right = st.columns([1.08, 0.92], gap="large")

    with left:
        st.subheader("🦋 Butterfly Effect · 영향 경로")
        if paths:
            render_mermaid(paths)
            for i, path in enumerate(paths, start=1):
                with st.expander(f"Step {i}. {path.get('variable', '경제 변수')}"):
                    st.markdown(f"**시작 요인:** {path.get('cause', '-')}")
                    st.markdown(f"**한국 경제 영향:** {path.get('korea_impact', '-')}")
                    st.write(path.get("explanation", ""))
        else:
            st.info("영향 경로가 생성되지 않았습니다.")

        st.subheader("📊 Impact Dashboard")
        render_indicator_chart(safe_list(result.get("indicators")))

    with right:
        st.subheader("🧭 핵심 분석")
        st.markdown('<div class="section-card">', unsafe_allow_html=True)
        st.markdown("**이해관계자 분석**")
        for person in safe_list(result.get("stakeholders")):
            st.markdown(f"**{person.get('name', '주체')}**")
            st.write(person.get("position", ""))
            st.caption(f"한국과의 연결: {person.get('korea_channel', '-')}")
        st.markdown("</div>", unsafe_allow_html=True)

        st.markdown('<div class="section-card">', unsafe_allow_html=True)
        st.markdown("**분석의 한계**")
        for limitation in safe_list(result.get("limitations")):
            st.markdown(f"- {limitation}")
        st.markdown("</div>", unsafe_allow_html=True)

    st.divider()
    st.subheader("⚖️ 시나리오 비교")
    scenarios = result.get("scenarios", {})
    opportunity = scenarios.get("opportunity", {}) if isinstance(scenarios, dict) else {}
    risk = scenarios.get("risk", {}) if isinstance(scenarios, dict) else {}
    col_a, col_b = st.columns(2)
    with col_a:
        st.markdown("### 🟢 Opportunity · 기회")
        st.markdown(f"**{opportunity.get('title', '기회 시나리오')}**")
        st.markdown("**발생 조건**")
        for item in safe_list(opportunity.get("conditions")):
            st.markdown(f"- {item}")
        st.markdown("**예상 효과**")
        for item in safe_list(opportunity.get("effects")):
            st.markdown(f"- {item}")
    with col_b:
        st.markdown("### 🔴 Risk · 위험")
        st.markdown(f"**{risk.get('title', '위험 시나리오')}**")
        st.markdown("**발생 조건**")
        for item in safe_list(risk.get("conditions")):
            st.markdown(f"- {item}")
        st.markdown("**예상 효과**")
        for item in safe_list(risk.get("effects")):
            st.markdown(f"- {item}")

    st.divider()
    st.subheader("🛠️ 대응 전략")
    gov, biz = st.columns(2)
    with gov:
        st.markdown("**정부의 대응**")
        for item in safe_list(result.get("policy", {}).get("government")):
            st.markdown(f"- {item}")
    with biz:
        st.markdown("**기업의 대응**")
        for item in safe_list(result.get("policy", {}).get("business")):
            st.markdown(f"- {item}")

    st.divider()
    st.subheader("📰 Evidence Cards · 참고 근거")
    evidence_cards = safe_list(result.get("evidence"))
    if evidence_cards:
        for item in evidence_cards:
            title = item.get("title", "참고 자료")
            url = item.get("url", "")
            date = item.get("date", "날짜 확인 필요")
            why = item.get("why_relevant", "")
            st.markdown(
                f"""
                <div class="section-card">
                  <strong>{title}</strong><br/>
                  <span class="muted">{date}</span><br/>
                  {why}<br/>
                  <a href="{url}" target="_blank" rel="noopener noreferrer">원문 열기 ↗</a>
                </div>
                """,
                unsafe_allow_html=True,
            )
    else:
        st.info("검색 근거가 없습니다. Tavily API Key를 설정하면 최신 자료 검색을 함께 사용할 수 있습니다.")

    with st.expander("원본 분석 JSON 보기"):
        st.json(result)

st.markdown("---")
st.caption(
    f"Global Economy AI · Prototype · {datetime.now().strftime('%Y-%m-%d')} | "
    "결과는 교육·탐색용이며 실제 경제 결과는 정책, 시장 상황, 외부 충격에 따라 달라질 수 있습니다."
)
