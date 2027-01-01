export function correction(id) {
  if (typeof id !== 'string' || !/^(?:\d{4}_\d{4,5}v\d+|post_[a-zA-Z0-9_-]{1,120})$/.test(id)) return null;
  const article = 'https://arxiv-ai-blog.vercel.app/papers/' + id;
  const title = '[해설 정정] ' + id;
  const body = ['해설: ' + article, '수정할 문장: ', '근거 (원문 절·표·링크): ', '제안: '].join('\r\n');
  const mail = 'mailto:hundeok@naver.com?subject=' + encodeURIComponent(title) + '&body=' + encodeURIComponent(body);
  const issue = 'https://github.com/hundeok/arxiv-ai-blog/issues/new?' + new URLSearchParams({title, body});
  return { article, mail, issue };
}

if (typeof document !== 'undefined') {
  const id = new URLSearchParams(location.search).get('paper');
  const links = correction(id);
  if (links) {
    const target = document.querySelector('#correction-target');
    const anchor = document.createElement('a');
    anchor.href = links.article;
    anchor.textContent = id;
    anchor.style.overflowWrap = 'anywhere';
    target.append('정정 대상: ', anchor, ' · 아래 버튼을 누르면 해설 주소가 작성란에 입력됩니다.');
    target.hidden = false;
    document.querySelector('#correction-mail').href = links.mail;
    document.querySelector('#correction-issue').href = links.issue;
  }
}
