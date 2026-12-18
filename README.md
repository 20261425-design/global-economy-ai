# Global Economy AI (국제경제 영향 분석기)

국제 사건이 한국 경제에 미치는 영향을 인과관계 중심으로 분석하는 Streamlit 프로토타입입니다.

## 1. 실행

Python 3.10 이상 권장.

```bash
# 가상환경 생성(선택)
python -m venv .venv

# Windows
.venv\Scripts\activate

# macOS / Linux
source .venv/bin/activate

pip install -r requirements.txt
```

프로젝트 폴더에 `.env` 파일을 만들거나 환경변수를 설정합니다.

```env
OPENAI_API_KEY=본인의_OpenAI_API_Key
TAVILY_API_KEY=선택사항_Tavily_API_Key
```

실행:

```bash
streamlit run app.py
```

## 2. 기능

- 자연어 사건 입력
- GPT-4o 기반 JSON 구조 분석
- 영향 경로 Mermaid 흐름도
- GDP·물가·환율의 시나리오 범위 Plotly 차트
- 기회/위험 시나리오 비교
- 국가·산업 이해관계자 분석
- 정부·기업 대응 전략
- Tavily를 통한 최신 뉴스 검색(선택 기능)
- 원본 분석 JSON 확인

## 3. API 키

- OpenAI API 키: 필수. https://platform.openai.com/api-keys
- Tavily API 키: 선택. https://tavily.com/

API 키를 코드에 직접 입력하거나 GitHub에 올리지 마세요. `.env` 파일은 저장소에 커밋하지 않는 것을 권장합니다.

## 4. 설계상 주의점

현재 버전의 경제 지표 값은 AI가 생성한 시나리오 범위이며 공식 전망치가 아닙니다.
서로 단위가 다른 지표를 한 차트에 표시하므로 수치 간 크기를 직접 비교하면 안 됩니다.
실서비스로 확장하려면 한국은행·통계청·관세청 등 공식 데이터 API를 연결하고,
모델이 제시한 숫자를 검증하는 별도 계산·검증 계층을 추가해야 합니다.

Mermaid는 CDN을 사용하므로 실행 환경에서 외부 인터넷 연결이 필요합니다.
