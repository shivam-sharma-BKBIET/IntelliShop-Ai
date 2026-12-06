import { useState, useEffect, useRef, Fragment } from 'react';
import Link from 'next/link';
import { sendChat, clearChat } from '../services/api';
import { BrandLogo } from '../components/BrandLogo';

type StoreLink = { store_name: string; url: string; note?: string };
type ChatProduct = {
  id: string;
  product_name: string;
  brand: string;
  category: string;
  price: number;
  original_price?: number | null;
  discount?: number;
  currency?: string;
  rating: number;
  review_count?: number;
  review_trust_score: number;
  specifications?: Record<string, string>;
  source?: string;
  source_url?: string;
  best_store?: string;
  lowest_store_price?: number;
  buy_recommendation?: string;
  buy_confidence?: number;
  buy_reason?: string;
  external_links?: StoreLink[];
};
type Msg = {
  role: 'user' | 'assistant';
  text: string;
  ts: string;
  products?: ChatProduct[];
  intent?: Record<string, unknown> | null;
  followups?: string[];
};

const STARTERS = [
  'Best laptop for coding & AI/ML under ₹70,000',
  'Best 5G smartphone under ₹25,000 with good camera',
  'Top noise-cancelling headphones under ₹30,000',
  'Compare MacBook Air vs Dell laptop',
  'Should I buy a laptop now or wait for a sale?',
  'Best budget smartwatch or running shoes',
];

const VERDICT_STYLE: Record<string, { label: string; color: string; bg: string; border: string }> = {
  BUY_NOW:   { label: '✓ Buy Now',   color: '#22c55e', bg: 'rgba(34,197,94,0.12)',   border: 'rgba(34,197,94,0.3)' },
  WAIT:      { label: '⏳ Wait',      color: '#f59e0b', bg: 'rgba(245,158,11,0.12)',  border: 'rgba(245,158,11,0.3)' },
  MONITOR:   { label: '◉ Monitor',   color: 'var(--accent2)', bg: 'rgba(99,102,241,0.12)',  border: 'rgba(99,102,241,0.3)' },
  BUY_BELOW: { label: '🎯 Buy Below', color: '#a855f7', bg: 'rgba(168,85,247,0.12)',  border: 'rgba(168,85,247,0.3)' },
};

function renderInlineFormatting(line: string) {
  const parts = line.split(/(\*\*[^*]+\*\*|\*[^*]+\*)/g);
  return parts.map((part, idx) => {
    if (part.startsWith('**') && part.endsWith('**') && part.length > 4) {
      return <strong key={idx} style={{ color: 'var(--text)', fontWeight: 700 }}>{part.slice(2, -2)}</strong>;
    }
    if (part.startsWith('*') && part.endsWith('*') && part.length > 2) {
      return <em key={idx} style={{ color: 'var(--accent-text)' }}>{part.slice(1, -1)}</em>;
    }
    return <Fragment key={idx}>{part}</Fragment>;
  });
}

function FormattedText({ text, isUser }: { text: string; isUser: boolean }) {
  if (isUser) {
    return <p style={{ fontSize: 14, color: 'white', margin: 0, lineHeight: 1.6, whiteSpace: 'pre-line' }}>{text}</p>;
  }
  const lines = text.split('\n');
  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 5, fontSize: 14, color: 'var(--text)', lineHeight: 1.6 }}>
      {lines.map((raw, idx) => {
        const line = raw.trim();
        if (!line) return <div key={idx} style={{ height: 4 }} />;
        if (line.startsWith('- ') || line.startsWith('• ')) {
          return (
            <div key={idx} style={{ display: 'flex', gap: 8, paddingLeft: 4 }}>
              <span style={{ color: 'var(--accent2)', fontWeight: 700 }}>•</span>
              <span>{renderInlineFormatting(line.slice(2))}</span>
            </div>
          );
        }
        return <p key={idx} style={{ margin: 0 }}>{renderInlineFormatting(line)}</p>;
      })}
    </div>
  );
}

export default function ChatPage() {
  const initialGreeting = (): Msg => ({
    role: 'assistant',
    text: "Hello! I'm **IntelliShop AI** — your personal shopping advisor.\nAsk me for recommendations, budget comparisons, review trust analysis, or live cross-store prices across **Amazon, Flipkart, Meesho, Ajio, Croma & Reliance Digital**!",
    ts: 'Ready',
  });

  const [msgs, setMsgs] = useState<Msg[]>([initialGreeting()]);
  const [input, setInput] = useState('');
  const [loading, setLoading] = useState(false);
  const [convId, setConvId] = useState<string | undefined>(undefined);
  const bottomRef = useRef<HTMLDivElement>(null);
  const inputRef = useRef<HTMLInputElement>(null);

  useEffect(() => {
    const localTime = new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' });
    setMsgs(prev => prev.length === 1 && prev[0].ts === 'Ready' ? [{ ...prev[0], ts: localTime }] : prev);
  }, []);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [msgs, loading]);

  const handleNewChat = async () => {
    if (convId) {
      try { await clearChat(convId); } catch { /* ignore */ }
    }
    setConvId(undefined);
    setMsgs([initialGreeting()]);
    setInput('');
    inputRef.current?.focus();
  };

  const send = async (text?: string) => {
    const msg = (text || input).trim();
    if (!msg || loading) return;
    setInput('');
    const ts = new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' });
    setMsgs(prev => [...prev, { role: 'user', text: msg, ts }]);
    setLoading(true);
    try {
      const res = await sendChat(msg, convId);
      setConvId(res.conversation_id);
      setMsgs(prev => [...prev, {
        role: 'assistant',
        text: res.message,
        ts: new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }),
        products: res.recommended_products || [],
        intent: res.intent || null,
        followups: res.suggested_followups || [],
      }]);
    } catch (e: unknown) {
      const detail = (e as { response?: { data?: { detail?: string } }; message?: string })?.response?.data?.detail
        || (e as { message?: string })?.message
        || 'Please check your connection and try again.';
      setMsgs(prev => [...prev, {
        role: 'assistant',
        text: `Sorry, I couldn't complete that request (${detail}). Please try again.`,
        ts: new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }),
      }]);
    } finally {
      setLoading(false);
      inputRef.current?.focus();
    }
  };

  return (
    <div className="chat-shell">
      {/* Header */}
      <div style={{
        padding: '12px 16px', borderBottom: '1px solid var(--border)',
        background: 'var(--header-bg)', flexShrink: 0,
        display: 'flex', alignItems: 'center', gap: 12, flexWrap: 'wrap',
      }}>
        <BrandLogo size={34} />
        <div style={{ minWidth: 0, flex: '1 1 160px' }}>
          <h1 style={{ fontSize: 15, fontWeight: 700, color: 'var(--text)', margin: 0, letterSpacing: '-0.2px' }}>
            AI Shopping Chat
          </h1>
          <p style={{ fontSize: 11.5, color: 'var(--text3)', margin: 0, overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>
            Multi-turn advisor · IBM watsonx.ai + Live store intelligence
          </p>
        </div>
        <div style={{ marginLeft: 'auto', display: 'flex', alignItems: 'center', gap: 10, flexShrink: 0 }}>
          <div style={{ display: 'flex', alignItems: 'center', gap: 6 }}>
            <span style={{ width: 7, height: 7, borderRadius: '50%', background: '#22c55e', boxShadow: '0 0 6px #22c55e' }} />
            <span style={{ fontSize: 12, color: 'var(--text2)' }}>Online</span>
          </div>
          {msgs.length > 1 && (
            <button
              onClick={handleNewChat}
              disabled={loading}
              style={{
                padding: '6px 12px', borderRadius: 8, fontSize: 12, fontWeight: 600,
                background: 'var(--chip-bg)', color: 'var(--text)',
                border: '1px solid var(--border2)', cursor: loading ? 'default' : 'pointer',
              }}
            >
              ↺ New Chat
            </button>
          )}
        </div>
      </div>

      {/* Messages */}
      <div style={{ flex: 1, overflowY: 'auto', padding: '16px 0' }}>
        <div style={{ maxWidth: 880, margin: '0 auto', padding: '0 14px', display: 'flex', flexDirection: 'column', gap: 16 }}>

          {/* Starter prompts — only when fresh */}
          {msgs.length === 1 && (
            <div className="animate-fade" style={{ marginBottom: 4 }}>
              <p style={{ fontSize: 11, fontWeight: 600, color: 'var(--text3)', letterSpacing: '0.8px', textTransform: 'uppercase', marginBottom: 10 }}>
                Try asking
              </p>
              <div style={{ display: 'flex', flexWrap: 'wrap', gap: 7 }}>
                {STARTERS.map(s => (
                  <button key={s} onClick={() => send(s)} style={{
                    padding: '7px 14px', borderRadius: 20, cursor: 'pointer', fontSize: 12, fontWeight: 500,
                    background: 'var(--chip-bg)', color: 'var(--text2)',
                    border: '1px solid var(--border)', transition: 'all 0.15s',
                  }}
                  onMouseEnter={e => { e.currentTarget.style.borderColor = 'rgba(99,102,241,0.5)'; e.currentTarget.style.color = '#a5b4fc'; }}
                  onMouseLeave={e => { e.currentTarget.style.borderColor = 'var(--border)'; e.currentTarget.style.color = 'var(--text2)'; }}
                  >{s}</button>
                ))}
              </div>
            </div>
          )}

          {/* Conversation messages */}
          {msgs.map((m, i) => {
            const isLatestAssistant = m.role === 'assistant' && i === msgs.length - 1;
            const compareIds = (m.products || []).map(p => p.id).slice(0, 3).join(',');
            const intentCategory = m.intent?.category as string | undefined;
            const intentBudget = m.intent?.budget as number | undefined;
            const intentBrands = (m.intent?.brands as string[] | undefined) || [];

            return (
              <div key={i} className="animate-fade" style={{ display: 'flex', flexDirection: 'column', gap: 10 }}>
                <div style={{
                  display: 'flex',
                  flexDirection: m.role === 'user' ? 'row-reverse' : 'row',
                  alignItems: 'flex-end', gap: 10,
                }}>
                  {m.role === 'assistant' && <div className="chat-avatar-hide-sm"><BrandLogo size={30} /></div>}

                  <div className={m.role === 'user' ? 'chat-bubble-user' : 'chat-bubble-ai'} style={{
                    padding: '12px 15px',
                    borderRadius: m.role === 'user' ? '14px 14px 4px 14px' : '14px 14px 14px 4px',
                    background: m.role === 'user'
                      ? 'linear-gradient(135deg, rgba(99,102,241,0.88), rgba(129,140,248,0.88))'
                      : 'var(--bubble-ai)',
                    border: m.role === 'user' ? 'none' : '1px solid var(--border)',
                    boxShadow: m.role === 'user'
                      ? '0 4px 20px rgba(99,102,241,0.25)'
                      : '0 2px 14px rgba(0,0,0,0.35)',
                  }}>
                    {m.role === 'assistant' && (
                      <div style={{
                        display: 'flex', alignItems: 'center', flexWrap: 'wrap', gap: 6,
                        fontSize: 10.5, color: 'var(--text3)', marginBottom: 6, fontWeight: 600,
                      }}>
                        <span>IntelliShop AI · {m.ts}</span>
                        {intentCategory && (
                          <span style={{ background: 'rgba(99,102,241,0.16)', color: 'var(--accent-text)', padding: '1px 7px', borderRadius: 10 }}>
                            {intentCategory}
                          </span>
                        )}
                        {intentBudget && (
                          <span style={{ background: 'rgba(34,197,94,0.14)', color: '#4ade80', padding: '1px 7px', borderRadius: 10 }}>
                            ≤ ₹{Number(intentBudget).toLocaleString('en-IN')}
                          </span>
                        )}
                        {intentBrands.map(b => (
                          <span key={b} style={{ background: 'rgba(168,85,247,0.15)', color: '#d8b4fe', padding: '1px 7px', borderRadius: 10 }}>
                            {b}
                          </span>
                        ))}
                      </div>
                    )}
                    <FormattedText text={m.text} isUser={m.role === 'user'} />
                    {m.role === 'user' && (
                      <div style={{ fontSize: 10, color: 'rgba(255,255,255,0.6)', marginTop: 5, textAlign: 'right' }}>{m.ts}</div>
                    )}
                  </div>
                </div>

                {/* Interactive Live Product Cards attached by AI Chat */}
                {m.role === 'assistant' && m.products && m.products.length > 0 && (
                  <div className="chat-cards-wrap">
                    <div style={{
                      display: 'grid',
                      gridTemplateColumns: 'repeat(auto-fit, minmax(min(250px, 100%), 1fr))',
                      gap: 10,
                    }}>
                      {m.products.map((p, idx) => {
                        const verdict = VERDICT_STYLE[p.buy_recommendation || 'BUY_NOW'] || VERDICT_STYLE.MONITOR;
                        const specEntries = Object.entries(p.specifications || {}).slice(0, 3);
                        return (
                          <div key={p.id || idx} style={{
                            background: 'var(--card-bg)',
                            border: idx === 0 ? '1px solid rgba(99,102,241,0.4)' : '1px solid var(--border)',
                            borderRadius: 12, padding: '13px 14px',
                            display: 'flex', flexDirection: 'column', justifyContent: 'space-between', gap: 10,
                          }}>
                            <div>
                              <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: 6, marginBottom: 6 }}>
                                <span style={{
                                  fontSize: 10, fontWeight: 700, letterSpacing: '0.4px',
                                  color: idx === 0 ? '#a5b4fc' : 'var(--text2)',
                                  textTransform: 'uppercase',
                                }}>
                                  {idx === 0 ? '★ Top AI Pick' : `Option #${idx + 1}`} · {p.brand}
                                </span>
                                <span style={{
                                  fontSize: 10.5, fontWeight: 700, padding: '2px 8px', borderRadius: 12,
                                  color: verdict.color, background: verdict.bg, border: `1px solid ${verdict.border}`,
                                }} title={p.buy_reason}>
                                  {verdict.label}
                                </span>
                              </div>

                              <Link href={`/product/${p.id}`} style={{
                                fontSize: 13.5, fontWeight: 700, color: 'var(--text)',
                                textDecoration: 'none', lineHeight: 1.35, display: 'block', marginBottom: 6,
                              }}>
                                {p.product_name}
                              </Link>

                              <div style={{ display: 'flex', alignItems: 'baseline', flexWrap: 'wrap', gap: 8, marginBottom: 7 }}>
                                <span style={{ fontSize: 17, fontWeight: 800, color: '#22c55e' }}>
                                  ₹{Number(p.price || 0).toLocaleString('en-IN')}
                                </span>
                                {p.original_price && p.original_price > p.price && (
                                  <span style={{ fontSize: 12, color: 'var(--text3)', textDecoration: 'line-through' }}>
                                    ₹{Number(p.original_price).toLocaleString('en-IN')}
                                  </span>
                                )}
                                {p.discount && p.discount > 0 ? (
                                  <span style={{ fontSize: 11, fontWeight: 700, color: '#4ade80' }}>
                                    {Math.round(p.discount)}% OFF
                                  </span>
                                ) : null}
                              </div>

                              <div style={{ fontSize: 11.5, color: 'var(--text2)', marginBottom: 8 }}>
                                ⭐ {p.rating}/5 · Trust {Math.round(p.review_trust_score)}/100
                                {p.best_store ? ` · Best: ${p.best_store}` : ''}
                              </div>

                              {specEntries.length > 0 && (
                                <div style={{ display: 'flex', flexWrap: 'wrap', gap: 5, marginBottom: 8 }}>
                                  {specEntries.map(([k, v]) => (
                                    <span key={k} style={{
                                      fontSize: 10.5, padding: '2px 7px', borderRadius: 6,
                                      background: 'var(--input-bg)', color: 'var(--text)',
                                      border: '1px solid var(--border)',
                                    }}>
                                      {k}: {v}
                                    </span>
                                  ))}
                                </div>
                              )}
                            </div>

                            {/* Store links + Product page link */}
                            <div style={{ borderTop: '1px solid var(--border)', paddingTop: 9 }}>
                              <div style={{ display: 'flex', flexWrap: 'wrap', gap: 5, marginBottom: 8 }}>
                                {(p.external_links || []).slice(0, 6).map(s => (
                                  <a
                                    key={s.store_name}
                                    href={s.url}
                                    target="_blank"
                                    rel="noopener noreferrer"
                                    style={{
                                      fontSize: 10.5, fontWeight: 600, padding: '3px 8px', borderRadius: 6,
                                      background: 'rgba(99,102,241,0.1)', color: 'var(--accent-text)',
                                      border: '1px solid rgba(99,102,241,0.22)', textDecoration: 'none',
                                    }}
                                  >
                                    {s.store_name} ↗
                                  </a>
                                ))}
                              </div>
                              <Link href={`/product/${p.id}`} style={{
                                display: 'inline-block', fontSize: 12, fontWeight: 600,
                                color: 'var(--accent2)', textDecoration: 'none',
                              }}>
                                Full Specs, Reviews &amp; Store Prices →
                              </Link>
                            </div>
                          </div>
                        );
                      })}
                    </div>

                    {m.products.length >= 2 && (
                      <div>
                        <Link href={`/compare?ids=${compareIds}`} style={{
                          display: 'inline-flex', alignItems: 'center', gap: 6,
                          padding: '6px 12px', borderRadius: 8, fontSize: 12, fontWeight: 600,
                          background: 'rgba(99,102,241,0.14)', color: 'var(--accent-text)',
                          border: '1px solid rgba(99,102,241,0.3)', textDecoration: 'none',
                        }}>
                          ⇄ Compare These {Math.min(m.products.length, 3)} Side-by-Side →
                        </Link>
                      </div>
                    )}
                  </div>
                )}

                {/* Contextual follow-up chips on latest assistant reply */}
                {isLatestAssistant && m.followups && m.followups.length > 0 && !loading && (
                  <div className="chat-cards-wrap" style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 6 }}>
                    {m.followups.map(f => (
                      <button
                        key={f}
                        onClick={() => send(f)}
                        style={{
                          padding: '5px 12px', borderRadius: 16, cursor: 'pointer', fontSize: 11.5, fontWeight: 500,
                          background: 'var(--chip-bg)', color: 'var(--accent-text)',
                          border: '1px solid rgba(99,102,241,0.28)', transition: 'all 0.15s',
                        }}
                      >
                        ↳ {f}
                      </button>
                    ))}
                  </div>
                )}
              </div>
            );
          })}

          {/* Typing indicator */}
          {loading && (
            <div className="animate-fade" style={{ display: 'flex', alignItems: 'center', gap: 10 }}>
              <BrandLogo size={30} />
              <div style={{
                padding: '11px 16px', borderRadius: '14px 14px 14px 4px',
                background: 'var(--bubble-ai)', border: '1px solid var(--border)',
                display: 'flex', gap: 8, alignItems: 'center',
              }}>
                <div style={{ display: 'flex', gap: 4 }}>
                  {[0, 1, 2].map(i => (
                    <span key={i} style={{
                      width: 6, height: 6, borderRadius: '50%',
                      background: '#818cf8', opacity: 0.6,
                      animation: `pulse-glow 1.2s ease-in-out ${i * 0.2}s infinite`,
                    }} />
                  ))}
                </div>
                <span style={{ fontSize: 12, color: 'var(--text2)' }}>
                  Searching live stores &amp; analysing with IBM watsonx.ai…
                </span>
              </div>
            </div>
          )}

          <div ref={bottomRef} />
        </div>
      </div>

      {/* Input */}
      <div style={{
        padding: '10px 14px', borderTop: '1px solid var(--border)',
        background: 'var(--header-bg)', flexShrink: 0,
      }}>
        <div style={{ maxWidth: 880, margin: '0 auto', display: 'flex', gap: 8 }}>
          <input
            ref={inputRef}
            value={input}
            onChange={e => setInput(e.target.value)}
            onKeyDown={e => e.key === 'Enter' && !e.shiftKey && send()}
            placeholder="Ask about products, comparisons, prices…"
            disabled={loading}
            style={{
              flex: 1, minWidth: 0, padding: '11px 14px',
              background: 'var(--input-bg)',
              border: '1px solid var(--border)',
              borderRadius: 10, fontSize: 14, color: 'var(--text)', outline: 'none',
              transition: 'all 0.15s',
            }}
            onFocus={e => { e.currentTarget.style.borderColor = 'rgba(99,102,241,0.5)'; e.currentTarget.style.boxShadow = '0 0 0 3px rgba(99,102,241,0.1)'; }}
            onBlur={e => { e.currentTarget.style.borderColor = 'var(--border)'; e.currentTarget.style.boxShadow = 'none'; }}
          />
          <button onClick={() => send()} disabled={loading || !input.trim()} style={{
            padding: '12px 20px', borderRadius: 10, cursor: loading || !input.trim() ? 'default' : 'pointer',
            background: loading || !input.trim() ? 'rgba(99,102,241,0.25)' : 'rgba(99,102,241,0.9)',
            color: 'white', border: 'none', fontSize: 14, fontWeight: 700,
            boxShadow: !loading && input.trim() ? '0 0 20px rgba(99,102,241,0.35)' : 'none',
            transition: 'all 0.15s', whiteSpace: 'nowrap',
          }}>
            Send →
          </button>
        </div>
        <p style={{ fontSize: 11, color: 'var(--text3)', textAlign: 'center', marginTop: 8 }}>
          Free for everyone · Live catalog data only — IntelliShop AI never fabricates prices or specs.
        </p>
      </div>
    </div>
  );
}
