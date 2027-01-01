export function compare(a, b) {
  if (![a,b].every(n => Number.isFinite(n) && n >= 0 && n <= 100)) return null;
  const delta = b - a;
  return [delta, a === 0 ? null : delta / a * 100, a === 100 ? null : delta / (100-a) * 100];
}

function renderLab() {
  const lab = document.querySelector('.lab');
  const fields = [...lab.querySelectorAll('input')];
  const results = lab.querySelector('#results');
  const fmt = new Intl.NumberFormat('ko-KR',{maximumFractionDigits:2,signDisplay:'exceptZero'});
  function update() {
    const values = compare(...fields.map(el => el.valueAsNumber));
    if (!values) {
      results.textContent = '두 칸 모두 0부터 100 사이의 숫자로 채워 주세요.';
      return;
    }
    results.replaceChildren(...values.map((value,i) => {
      const cell = document.createElement('div');
      cell.textContent = ['정확도 차이','정확도 상대 변화율','오류 감소율'][i];
      const number = document.createElement('strong');
      number.textContent = value === null ? '기준이 0' : fmt.format(value)+(i ? '%' : '%p');
      cell.append(number);
      return cell;
    }));
    if (values[0] < 0) results.append('오류 감소율이 음수이면 오류가 늘었다는 뜻입니다.');
    if (values.includes(null)) results.append('기준이 0인 비율은 계산할 수 없습니다.');
  }
  lab.addEventListener('input',update);
  for (const button of lab.querySelectorAll('button')) {
    button.onclick = () => {
      const pair = button.dataset.values.split(',');
      fields.forEach((field,i)=>{field.value = pair[i];});
      update();
    };
  }
  for (const link of document.querySelectorAll('a[href^="/papers/"]')) {
    link.addEventListener('click',()=>window.gtag?.('event','guide_paper_open',{
      guide_id:'metrics', paper_id:link.pathname.split('/').pop()
    }));
  }
  update();
  lab.hidden = false;
}

if (typeof document !== 'undefined') renderLab();
