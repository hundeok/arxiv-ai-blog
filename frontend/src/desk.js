export const topicReports = {
  '2609_11864v1':'/topics/self-correction/',
  '2610_13672v1':'/topics/self-correction/',
  '2612_41283v1':'/topics/long-context/',
  '2608_01247v1':'/topics/long-context/',
  '2611_14309v1':'/topics/agent-evaluation/',
  '2610_37571v1':'/topics/agent-evaluation/',
};

export const pages = {
  '/': ['홈', 'AI 논문 한국어 해설과 연구 동향', '최신 arXiv 논문의 핵심과 한계를 한국어로 읽고, 주제별 흐름과 비교 분석을 살펴보세요.'],
  '/tools/': ['도구함', 'AI 연구 도구함', 'AI 자기수정 전후의 정확도, 추론 시간, 도구 선택 정밀도와 재현율을 계산합니다.'],
  '/topics/self-correction/': ['자기수정', 'LLM 자기수정은 언제 정확도를 높일까?', 'RetroThinker와 UPTURN을 비교하고, 오답을 고친 수와 정답을 잃은 수로 자기수정의 순효과를 계산합니다.'],
  '/topics/long-context/': ['긴 문맥', '긴 문맥 처리: 속도와 KV 캐시 품질을 따로 재는 법', 'HyLin과 RestoreKV의 실험 조건을 비교하고 첫 응답과 후속 질문의 병목을 구분합니다.'],
  '/topics/agent-evaluation/': ['에이전트 평가', 'AI 에이전트가 요청을 빠뜨릴 때 확인할 두 가지', 'MMDM과 TeamGym을 통해 도구 선택 오류와 정보 전달 실패를 구분합니다.'],
  '/archive/': ['논문 검색', 'AI 논문 검색 · 전체 아카이브', '제목, 연구자, 기관과 연구 주제로 한국어 해설을 검색하고 코드 공개 논문을 모아보세요.'],
  '/insights/': ['인사이트', 'AI 연구 트렌드와 주간 인사이트', '최근 30일과 직전 30일의 주제별 비중 변화, 주간 핵심 논문과 실무 시사점을 비교합니다.'],
  '/compare/': ['대조 분석', 'AI 논문 비교 · 실험과 한계', '연구 질문과 실험 조건, 도입 난이도를 두 논문씩 나란히 살펴봅니다.'],
  '/lab/': ['리서치 랩', '분야별 필독 AI 논문', '코드와 도해 등 연구 자료를 함께 볼 수 있는 논문을 분야별로 선별했습니다.'],
  '/lab/code/': ['코드 랩', '오픈소스 AI 논문과 구현 코드', '논문 해설에서 공개 저장소까지 이어지는 주제별 구현 사례를 살펴보세요.'],
  '/lab/lineage/': ['기술 연표', 'AI 기술 계보와 연구 연표', '분야별·연구 기관별 주요 논문을 시간순으로 연결해 기술의 변화를 살펴봅니다.'],
  '/lab/glossary/': ['개념 도감', 'AI 용어와 개념 도감', 'AI 연구 용어의 의미를 익히고 해당 개념을 적용한 논문을 찾아보세요.'],
  '/lab/dossier/': ['특집호', 'AI 연구 심층 특집', '여러 논문에서 발견한 변화와 도입 전 검토할 항목을 주제별로 정리합니다.'],
};
export const labPath = id => id === 'best' ? '/lab/' : '/lab/' + id + '/';
export function movements(insights) {
  return (insights?.topic_distribution || []).filter(t => Number.isFinite(t.period_delta_pct))
    .sort((a,b) => Math.abs(b.period_delta_pct) - Math.abs(a.period_delta_pct));
}
export function keywordGroups(list) {
  const groups = new Map();
  for (const item of list) {
    const key = /^(agents?|agentic)$/i.test(item.keyword) ? 'agent' : item.keyword;
    if (!groups.has(key)) groups.set(key, []);
    groups.get(key).push(item);
  }
  return [...groups];
}

export function searchId(query) {
  const match = query.trim().match(/^(?:arxiv:\s*|https?:\/\/(?:www\.)?arxiv\.org\/(?:abs|pdf|html)\/)?(\d{4}[._]\d{4,5}(?:v\d+)?)(?:\.pdf)?\/?(?:[?#].*)?$/i);
  return match ? readerId(match[1].toLowerCase()) : null;
}

export function readerId(value) {
  if (typeof value !== 'string') return null;
  if (/^post_[A-Za-z0-9_-]{1,120}$/.test(value)) return value;
  return /^\d{4}[._]\d{4,5}(?:v\d+)?$/.test(value) ? value.replace('.', '_') : null;
}
