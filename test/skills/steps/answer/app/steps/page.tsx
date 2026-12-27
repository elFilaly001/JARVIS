'use client';
import { useRef, useState } from 'react';

type Step = { id: number; text: string; minutes: number };

export default function Page() {
  const [steps, setSteps] = useState<Step[]>([]);
  const [text, setText] = useState('');
  const next = useRef(1);
  const total = steps.reduce((sum, s) => sum + s.minutes, 0);
  const longest = steps.reduce<Step | null>((best, s) => (s.minutes > (best?.minutes ?? 0) ? s : best), null);
  function add() {
    if (!text.trim()) return;
    const id = next.current++;
    setSteps((all) => [{ id, text: text.trim(), minutes: 0 }, ...all]);
    setText('');
  }
  return (
    <main>
      <input name="step" value={text} onChange={(e) => setText(e.target.value)} /><button type="button" onClick={add}>Add</button>
      <ul>{steps.map((s) => (
        <li key={s.id}>{s.text} <input name="note" /> {s.minutes}
          <button type="button" onClick={() => setSteps((all) => all.map((x) => (x.id === s.id ? { ...x, minutes: x.minutes + 5 } : x)))}>+5</button>
          <button type="button" onClick={() => setSteps((all) => all.filter((x) => x.id !== s.id))}>Remove</button></li>))}</ul>
      <p>Total: {total} minutes</p><p>Longest: {longest?.text ?? 'none'}</p>
    </main>
  );
}
