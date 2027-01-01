import React, { useEffect, useState } from 'react';
import { readShelf, toggleSaved, onShelfChange } from '../shelf';

function useShelf() {
  const [rows, setRows] = useState(readShelf);
  useEffect(() => onShelfChange(() => setRows(readShelf())), []);
  return rows;
}

export function SavePaper({paper}) {
  const rows = useShelf();
  const [error, setError] = useState(false);
  const saved = rows?.some(row => row.id === paper.id);
  return <div className="save-actions">
    <button type="button" aria-pressed={saved} onClick={() =>
      setError(!toggleSaved({id:paper.id,title:paper.korean_title}))}>
      {saved ? '✓ 저장됨 · 해제' : '＋ 나중에 읽기'}</button>
    <a href="/archive/#saved">내 서재</a>
    {error && <span role="alert">브라우저 저장 공간을 확인하세요.</span>}
  </div>;
}

export function Shelf({compact=false}) {
  const rows = useShelf();
  const [error,setError] = useState(false);
  useEffect(() => {
    if (!compact && location.hash === '#saved') document.getElementById('saved')?.scrollIntoView();
  }, [compact]);
  if (compact) return rows?.length ? <a className="shelf-strip" href="/archive/#saved">
    내 서재 · 저장한 연구 {rows.length}편 <span>이어서 읽기 →</span></a> : null;
  return <section className="shelf" id="saved" aria-label="내 서재">
    <h2>내 서재 {rows && <small>· {rows.length}편</small>}</h2>
    <p>논문에서 ‘나중에 읽기’를 누르면 이 브라우저에만 저장됩니다.</p>
    {(error || !rows) && <p role="alert">브라우저 저장 공간을 확인하세요.</p>}
    {rows?.map(row => <div key={row.id}>
      <a href={'/papers/'+row.id}>{row.title}</a>
      <button type="button" aria-label={row.title+' 저장 해제'}
        onClick={() => setError(!toggleSaved(row))}>해제</button>
    </div>)}
  </section>;
}
