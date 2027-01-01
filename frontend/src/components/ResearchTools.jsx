import React, { useEffect, useState } from 'react';
import { latency, selection, revision } from '../research-tools';
import { track } from './Analytics';
import { pages } from '../desk';

const timePath = '/topics/long-context/';
const teamPath = '/topics/agent-evaluation/';
const revisionPath = '/topics/self-correction/';
const specs = {
  revision: {
    title:'자기수정 전후 정확도', path:revisionPath,
    intro:'같은 문제를 수정 전후에 같은 기준으로 채점하세요. 답을 바꾸지 않은 문제도 포함합니다. 처음 두 예시는 정확도 변화가 같지만 잃어버린 정답 수가 다릅니다.',
    labels:['정답 → 정답','정답 → 오답','오답 → 정답','오답 → 오답'],
    samples:[['정답 유지',80,0,5,15],['정답 10개 손실',70,10,15,5],['수정 후 악화',65,15,5,15]],
    formula:'정확도 변화(%p) = (고친 오답 수 − 잃은 정답 수) ÷ 전체 문항 수 × 100. 오답 회복률은 처음 틀린 문제 중 맞힌 비율, 정답 손실률은 처음 맞힌 문제 중 틀린 비율입니다. 분모가 0이면 —로 표시합니다.',
    error:'각 칸에 0~10억 사이 정수를 넣고 최소 한 문항을 포함하세요.',
    calculate:revision,
    output:r=>[['전체',r.total,'문항'],['수정 전',r.before,'%'],['수정 후',r.after,'%'],['정확도 변화',r.delta,'%p'],['정답 순증감',r.net,'개'],['오답 회복률',r.recovery,'%'],['정답 손실률',r.regression,'%']]
  },
  latency: {
    title:'단계별 추론 시간', path:timePath,
    intro:'검색과 통신, 입력 처리, 출력 생성이 순서대로 끝나는 요청 하나를 가정합니다. 단계가 겹치거나 대기열이 달라지는 환경의 실측값은 아닙니다.',
    labels:['검색·통신 등 고정 시간 (ms)','입력 처리 (ms)','출력 생성 (ms)','입력 가속 배수','출력 가속 배수'],
    samples:[['긴 입력',400,1200,400,2,1],['긴 출력',400,400,1200,2,1],['고정 시간 증가',1200,400,400,2,1]],
    formula:'변경 후 시간 = 고정 시간 + 입력 시간 ÷ 입력 배수 + 출력 시간 ÷ 출력 배수. 총 가속은 기존 시간을 변경 후 시간으로 나눈 값입니다. 1배는 변화 없음, 0.5배는 두 배의 시간이 걸린다는 뜻입니다.',
    error:'시간은 0~10억 ms이고 합이 0보다 커야 합니다. 배수는 0.001~10,000 사이로 입력하세요.',
    calculate:latency,
    output:r=>[['기존',r.before,'ms'],['변경 후',r.after,'ms'],['총 가속',r.speed,'배'],['시간 절감',r.saved,'%']]
  },
  selection: {
    title:'도구 선택 정밀도·재현율', path:teamPath,
    intro:'하나의 요청에서 선택한 도구 종류를 셉니다. 같은 도구의 반복 호출은 한 번만 셉니다. 실행 순서나 인수, 실제 처리 성공 여부는 별도입니다.',
    labels:['필요해서 고른 수','필요하지만 빠진 수','불필요하게 고른 수'],
    samples:[['하나 누락',2,1,0],['하나 과잉',2,0,1],['모두 일치',3,0,0]],
    formula:'정밀도 = 맞게 고른 수 ÷ 고른 수. 재현율 = 맞게 고른 수 ÷ 필요한 수. F1은 두 비율의 조화평균입니다. 분모가 0인 비율은 —로 표시합니다. 누락과 과잉이 모두 없어야 완전 일치입니다.',
    error:'0~10억 사이 정수를 입력하세요. 필요한 도구와 고른 도구가 모두 없는 요청은 평가에서 제외합니다.',
    calculate:selection,
    output:r=>[['정밀도',r.precision,'%'],['재현율',r.recall,'%'],['F1',r.f1,'%'],['완전 일치',r.exact?'예':'아니요','']]
  }
};

const fmt = new Intl.NumberFormat('ko-KR',{maximumSignificantDigits:5});
function Calculator({kind}) {
  const spec = specs[kind];
  const counts = kind !== 'latency';
  const [values,setValues] = useState(()=>spec.samples[0].slice(1).map(String));
  const result = spec.calculate(values.map(v=>v==='' ? NaN : Number(v)));
  return <section className="workpad" id={kind} aria-labelledby={kind+'-heading'}>
    <h2 id={kind+'-heading'}>{spec.title}</h2>
    <p>{spec.intro}</p>
    <div className="work-presets">{spec.samples.map(([name,...args])=>
      <button type="button" key={name} onClick={()=>setValues(args.map(String))}>{name}</button>)}</div>
    <div className="work-inputs">{spec.labels.map((label,i)=>
      <label key={label}>{label}<input type="number" min={!counts && i>2?0.001:0} max={!counts && i>2?10000:1e9}
        step={counts?1:'any'} inputMode={counts?'numeric':'decimal'}
        value={values[i]} onChange={e=>setValues(values.map((v,j)=>i===j?e.target.value:v))}/></label>)}</div>
    <div role="status" aria-live="polite" aria-atomic="true" className="work-results">
      {result ? spec.output(result).map(([name,n,unit])=><div key={name}>{name}
        <strong>{n===null?'—':typeof n==='string'?n:(Number.isInteger(n)?n.toLocaleString('ko-KR'):fmt.format(n))+unit}</strong></div>) : spec.error}
    </div>
    <details><summary>계산식과 해석</summary>{spec.formula}</details>
    <a href={spec.path}>{pages[spec.path][1]} →</a>
  </section>;
}

function Paper({id,children}) {
  return <a href={'/papers/'+id} onClick={()=>track('topic_paper_open',{paper_id:id})}>{children}</a>;
}

function SelfCorrection() {
  return <>
    <p className="work-lede">AI 튜터가 100문제 중 80개를 맞혔습니다. 답을 다시 검토한 뒤에는 85개를 맞혔습니다. 처음 맞힌 80개는 모두 그대로일까요?</p>
    <h2>같은 85점, 다른 두 튜터</h2>
    <p>튜터 A는 틀린 답 5개를 고치고 맞힌 답은 그대로 뒀습니다. 튜터 B는 틀린 답을 15개나 고쳤지만 맞힌 답 10개를 틀리게 바꿨습니다. 두 튜터의 점수는 같아도 처음에 옳은 풀이를 쓴 학생 80명 중 B의 조언으로 오답을 받는 학생은 10명입니다.</p>
    <p>이 가상 수업에서 B는 처음 틀린 문제의 75%를 회복하고, 처음 맞힌 문제의 12.5%를 잃었습니다. 두 비율을 그대로 빼면 안 됩니다. 20문제와 80문제가 각각 분모이기 때문입니다. 전체 정확도 변화는 (15 − 10) ÷ 100으로 5%p입니다.</p>
    <a href="/tools/#revision">두 튜터의 결과를 바꿔서 계산하기 →</a>
    <h2>음성 모델에서 ‘수정’ 한 번은 무엇을 셀까?</h2>
    <p>RetroThinker는 질문을 다 듣기 전에 시작한 풀이를 나중에 되짚습니다. 조기 추론 설정 65%에 선호 학습을 적용한 사례 분석에서 수정의 42%는 원래 단계와 논리적으로 같다고 분류됐습니다. 세고 있는 것은 최종 답이 아니라 풀이 중 수정입니다.</p>
    <p>예를 들어 “12에서 4를 빼자”를 “12 − 4를 계산하자”로 고쳤다면 문장이 달라져도 계산은 그대로입니다. 한 문제에서 여러 번 수정할 수도 있으므로 이 42%를 계산기의 ‘정답 → 정답’ 칸에 넣을 수 없습니다.</p>
    <p><Paper id="2609_11864v1">RetroThinker 한국어 해설</Paper> · <a href="https://arxiv.org/html/2609.11864v1">원문 표 I와 수정 분류</a></p>
    <h2>수학 모델의 평균 점수로는 무엇을 모를까?</h2>
    <p>UPTURN은 풀이를 어디서부터 다시 시작할지 고릅니다. 표 1의 Qwen3-4B에서 AIME24 평균 정확도는 Base@32가 32.6%, UPTURN@16이 50.8%입니다. 18.2%p 차이지만 처음 생성하는 풀이 수도 다릅니다. 같은 답안 한 장씩을 고치기 전후로 채점한 기록이 아닙니다.</p>
    <p><Paper id="2610_13672v1">UPTURN 한국어 해설</Paper> · <a href="https://arxiv.org/html/2610.13672v1">원문 표 1</a></p>
    <h2>내 모델을 시험한다면</h2>
    <ol>
      <li>문제마다 처음 만든 답 하나를 저장합니다. 수정하지 않은 답도 남겨 둡니다.</li>
      <li>같은 채점표로 최초 답과 최종 답을 독립적으로 판정합니다. 채점이 불가능했던 건수는 따로 공개합니다.</li>
      <li>각 문제를 네 칸 중 한 곳에만 넣습니다. 정답 손실이 크다면 고친 문제부터 살펴보고, 새로 주어진 단서가 있었는지 확인합니다.</li>
      <li>같은 시간 한도에서 처음부터 다시 푼 결과와도 비교합니다. 단순히 더 오래 계산한 효과와 수정 방식의 차이를 구별하기 위해서입니다.</li>
    </ol>
    <p>학생에게 최초 풀이까지 보여주는 서비스라면 정답을 뒤집은 사례가 중요합니다. 최종 답만 보여준다면 문항별 오류의 심각도와 추가 대기 시간도 함께 비교하세요.</p>
    <a href="/guides/metrics/">정확도 변화와 오류 감소율 구별하기 →</a>
  </>;
}

function LongContext() {
  return <>
    <p className="work-lede">한 번에 긴 문서를 읽을 때와 같은 문서에 계속 질문할 때는 비용이 생기는 지점이 다릅니다. 첫 응답이 늦은지, 두 번째 질문에서 중요한 단서를 잃는지부터 나눠 봅니다.</p>
    <h2>속도가 문제라면 시간을 쪼갭니다</h2>
    <p>HyLin 연구진은 A800 GPU 8개, 64K 토큰에서 전체 어텐션을 쓰는 Qwen2.5-VL과 비교했습니다. 입력은 2.1배, 출력은 3.6배 빨랐습니다. 두 배수를 곱하면 앞에서 절약한 시간을 뒤에서 다시 절약한다고 가정하는 셈입니다.</p>
    <p><Paper id="2612_41283v1">HyLin 한국어 해설</Paper> · <a href="https://arxiv.org/html/2612.41283v1">원문 그림 5</a></p>
    <h2>같은 문서의 두 번째 답이 틀린다면</h2>
    <p>RestoreKV는 처음 문서를 읽고 남겨 둔 계산 결과를 줄일 때 사라지는 정보를 다룹니다. Qwen3-4B에서 캐시를 5%만 유지한 RULER-4K 실험의 KVzip 점수가 38.2에서 73.2로 올랐습니다. 이 35점 차이는 지연 시간의 감소율이 아닙니다.</p>
    <p><Paper id="2608_01247v1">RestoreKV 한국어 해설</Paper> · <a href="https://arxiv.org/html/2608.01247v1">원문 서론과 표 2</a></p>
    <h2>실험 설계 · 먼저 줄일 1초 찾기</h2>
    <p>편집부 예시입니다. 총 2초인 요청 두 개에서 입력만 2배로 가속합니다. 긴 입력 요청은 입력 처리에 1.2초가 걸려 0.6초를 아낍니다. 긴 출력 요청은 입력 처리에 0.4초만 써서 0.2초를 아낍니다. 같은 개선이지만 절감 시간은 3배 차이입니다.</p>
    <p>같은 문서로 첫 질문과 후속 질문을 분리해 재고, 각 답에서 출처 문장을 다시 찾을 수 있는지도 기록하세요. 속도가 좋아졌는데 후속 답변에서 예외 조항을 놓쳤다면 캐시를 줄이기 전 조건과 대조해 봅니다.</p>
    <a href="/tools/#latency">두 요청을 계산기로 비교하기 →</a>
    <p><a href="/guides/efficiency/">문서 압축까지 포함해 비교하기</a> · <a href="/archive/?subject=효율화">효율화 논문 전체</a></p>
  </>;
}

function AgentEvaluation() {
  return <>
    <p className="work-lede">고객이 배송지 변경과 영수증 재발송을 함께 요청했습니다. 잘못된 답을 받은 이유가 도구 선택에 있을까요, 아니면 한 에이전트가 받은 요청이 다른 쪽에 전달되지 않았을까요?</p>
    <h2>먼저 누락과 과잉을 구별합니다</h2>
    <p>MMDM 표 2에서 WeMM-JEV 27B의 단일 선택 정확도는 76.00%, 복수 선택은 36.81%입니다. 두 과제의 문항은 다릅니다. 고객지원 시스템에 적용할 만한 부분은 점수 자체보다, 정답 집합을 모두 골라야 성공으로 간주하는 채점 방식입니다.</p>
    <p><Paper id="2611_14309v1">MMDM 한국어 해설</Paper> · <a href="https://arxiv.org/html/2611.14309v1#S4">원문 표 2</a></p>
    <h2>둘 다 실패지만 고치는 방법이 다릅니다</h2>
    <p>편집부 예시에서 두 도구 중 배송지만 바꾸면 정밀도는 100%, 재현율은 50%입니다. 반대로 두 도구를 모두 고르고 불필요한 주문 취소까지 선택하면 정밀도는 약 66.7%, 재현율은 100%입니다. 완전 일치 채점에서는 둘 다 0점입니다.</p>
    <p>첫 번째는 요청 분해를, 두 번째는 실행 전 허용 목록과 확인 절차를 먼저 점검하세요. 정밀도와 재현율만으로는 주문 취소처럼 피해가 큰 행동의 심각도를 구별할 수 없습니다.</p>
    <h2>누락된 요청은 어디서 사라졌을까?</h2>
    <p>TeamGym에서는 한 모델에 단서를 모두 준 경우보다 팀에 나눠 준 경우의 평균 성공률이 22.9%p 낮았습니다. 팀이 직접 단서를 찾아야 할 때는 나눠 받은 경우보다 19.9%p 더 낮았습니다. 도구 선택을 직접 평가한 결과는 아닙니다.</p>
    <p><Paper id="2610_37571v1">TeamGym 한국어 해설</Paper> · <a href="https://arxiv.org/html/2610.37571v1">원문 서론</a></p>
    <p>실제 요청을 가린 모의 환경에서 같은 사례를 다시 실행합니다. 최종 담당자에게 두 요청을 모두 보여주자 누락이 사라진다면 전달 기록을 확인합니다. 두 요청을 보고도 하나만 고른다면 선택 기준을 조사합니다. 실제 주문 처리 없이 호출 계획만 비교하세요.</p>
    <a href="/tools/#selection">누락과 과잉을 계산기로 비교하기 →</a>
    <p><a href="/guides/metrics/">정확도 차이 읽기</a> · <a href="/archive/?subject=AI%20에이전트">AI 에이전트 논문 전체</a></p>
  </>;
}

export default function ResearchTools({path}) {
  useEffect(()=>{
    const id = window.location.hash.slice(1);
    if (path==='/tools/' && Object.hasOwn(specs,id)) document.getElementById(id)?.scrollIntoView();
  },[path]);
  if (path==='/tools/') return <div className="workbench">
    <p>예시를 누르거나 직접 값을 바꿔 보세요. 입력값은 저장하거나 전송하지 않습니다.</p>
    <nav className="desk-guides" aria-label="계산기 선택">
      <a href="#latency"><small>01 · 속도</small>추론 시간 ↓</a>
      <a href="#selection"><small>02 · 정확성</small>정밀도와 재현율 ↓</a>
      <a href="/guides/metrics/"><small>03 · 변화율</small>정확도와 오류 감소율 ↗</a>
      <a href="#revision"><small>04 · 자기수정</small>오답 회복과 정답 손실 ↓</a>
    </nav>
    <Calculator kind="latency"/>
    <Calculator kind="selection"/>
    <Calculator kind="revision"/>
    <p>예시는 논문 실측값이 아닙니다. <a href="/contact/">계산 오류 제보</a></p>
  </div>;
  return <article className="workbench report">
    <a href="/tools/">← 연구 도구함</a>
    {path===timePath ? <LongContext/> : path===revisionPath ? <SelfCorrection/> : <AgentEvaluation/>}
    <footer>ArXiv Desk · 원문 v1 기준 · AI를 활용한 비교 해설입니다. 실험 설계와 예시는 편집부 해석입니다. <a href="/ai-policy/">AI 활용 고지</a> · <a href="/contact/">정정 요청</a></footer>
  </article>;
}
