import { useEffect, useRef, useState, type FormEvent } from 'react';
import { API_BASE_URL, price, safeLink } from './api';
import { type Language } from './i18n';
import { AssistantListing, type AssistantListingData } from './AssistantListing';

type Source = { url: string; area?: string; price?: number; currency?: string };
type Message = { role: 'user' | 'assistant'; text: string; sources?: Source[]; listings?: AssistantListingData[] };

export function RentalAssistant({ lang }: { lang: Language }) {
  const am = lang === 'am';
  const [open, setOpen] = useState(false);
  const [input, setInput] = useState('');
  const [messages, setMessages] = useState<Message[]>([]);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState(false);
  const end = useRef<HTMLDivElement>(null);
  const field = useRef<HTMLInputElement>(null);
  useEffect(() => { if (open) field.current?.focus(); }, [open]);
  useEffect(() => { end.current?.scrollIntoView({ block:'nearest' }); }, [messages, busy]);
  async function submit(e: FormEvent) {
    e.preventDefault();
    const question = input.trim();
    if (!question || busy) return;
    setMessages(m => [...m, { role:'user', text:question }]);
    setInput(''); setBusy(true); setError(false);
    try {
      const response = await fetch(API_BASE_URL + '/api/v1/assistant', {
        method:'POST', headers:{ 'Content-Type':'application/json' },
        body:JSON.stringify({ message:question }), signal:AbortSignal.timeout(60000)
      });
      if (!response.ok) throw new Error('Unavailable');
      const data = await response.json() as { reply:string; sources:Source[]; listings?:AssistantListingData[] };
      setMessages(m => [...m, { role:'assistant', text:data.reply, sources:data.sources, listings:data.listings }]);
    } catch { setError(true); }
    finally { setBusy(false); }
  }
  return <div className="mb-assistant">
    {open && <section className="mb-assistant-panel" aria-label={am ? 'የኪራይ ረዳት' : 'Rental assistant'}>
      <header><strong>{am ? 'የኪራይ ረዳት' : 'Rental assistant'}</strong>
        <button type="button" onClick={() => setOpen(false)} aria-label={am ? 'ዝጋ' : 'Close'}>×</button></header>
      <p className="mb-assistant-note">{am ? 'ጥያቄዎች ወደ Gemini ይላካሉ።' : 'Questions are sent to Gemini to answer using listing data.'}</p>
      <div className="mb-assistant-log" aria-live="polite">
        {!messages.length && <p>{am ? 'ስለ ኪራይ ቤቶች ይጠይቁ።' : 'Ask about homes, areas or monthly rents.'}</p>}
        {messages.map((m,i) => <div key={i} className={'mb-assistant-message ' + m.role}>
          <p>{m.text}</p>
          {m.listings?.map((h,j) => <AssistantListing key={j} home={h} index={j} am={am}/>)}
          {!!m.sources?.length && <ol>{m.sources.map((s,j) => safeLink(s.url) &&
            <li key={j}><a href={safeLink(s.url)} target="_blank" rel="noreferrer">
              [{j+1}] {s.area || 'Listing'} · {price(s.price,s.currency)} ↗
            </a></li>)}</ol>}
        </div>)}
        {busy && <p>{am ? 'በመመለስ ላይ…' : 'Thinking…'}</p>}
        {error && <p role="alert">{am ? 'ረዳቱ አሁን አይገኝም። እንደገና ይሞክሩ።' : 'Assistant unavailable. Check Gemini configuration or try again.'}</p>}
        <div ref={end}/>
      </div>
      <form onSubmit={submit}>
        <input ref={field} value={input} maxLength={1000} onChange={e => setInput(e.target.value)}
          placeholder={am ? 'ጥያቄዎን ይጻፉ' : 'Ask about rentals…'} aria-label={am ? 'ጥያቄ' : 'Rental question'}/>
        <button disabled={busy || !input.trim()}>{am ? 'ላክ' : 'Send'}</button>
      </form>
    </section>}
    <button type="button" className="mb-assistant-toggle" aria-expanded={open}
      aria-label={open ? (am ? 'ረዳቱን ዝጋ' : 'Close assistant') : (am ? 'የኪራይ ረዳት' : 'Ask rental assistant')}
      title={am ? 'የኪራይ ረዳት' : 'Rental AI assistant'} onClick={() => setOpen(!open)}>
      {open ? <span aria-hidden="true" className="mb-assistant-x">×</span> :
        <svg width="34" height="34" viewBox="0 0 40 40" fill="none" aria-hidden="true">
          <path d="M5 19 17 9l12 10v13H5V19Z" stroke="currentColor" strokeWidth="2.6" strokeLinejoin="round"/>
          <path d="M13 32V22h8v10M29 4l1.8 5.2L36 11l-5.2 1.8L29 18l-1.8-5.2L22 11l5.2-1.8L29 4Z"
            stroke="currentColor" strokeWidth="2.3" strokeLinejoin="round"/>
        </svg>}
    </button>
  </div>;
}
