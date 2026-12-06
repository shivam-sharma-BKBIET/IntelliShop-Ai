import Link from 'next/link';
import { useState } from 'react';
import { useRouter } from 'next/router';

const QUICK_SEARCHES = [
  "Best laptop under ₹70,000 for AI/ML",
  "Samsung Galaxy S24 Ultra",
  "Sony WH-1000XM5 headphones",
  "MacBook Pro M3 Pro",
  "Budget phone under ₹15,000",
];

const FEATURES = [
  {
    icon: '🧠',
    title: 'Intent-Aware AI',
    desc: 'Understands budget, specs, use-case and priorities from natural language. No forms needed.',
    color: 'var(--accent2)',
  },
  {
    icon: '⌕',
    title: 'Multi-Modal Search',
    desc: 'Search by text, upload a product image, or use voice. Powered by IBM watsonx.ai.',
    color: '#22c55e',
  },
  {
    icon: '📊',
    title: 'Price Intelligence',
    desc: 'Current price vs. 30-day average. Detects the best time to buy with confidence scores.',
    color: '#f59e0b',
  },
  {
    icon: '⭐',
    title: 'Review Intelligence',
    desc: 'AI sentiment analysis, review trust scoring, suspicious pattern detection.',
    color: '#06b6d4',
  },
  {
    icon: '🌿',
    title: 'Sustainability Score',
    desc: 'Energy efficiency, repairability, recyclability — scored from available evidence.',
    color: '#22c55e',
  },
  {
    icon: '✅',
    title: 'Buy / Wait Prediction',
    desc: 'BUY NOW · WAIT · MONITOR · BUY BELOW ₹X — with reasoning and confidence.',
    color: '#a855f7',
  },
];

const STEPS = [
  { n: '01', title: 'Describe what you need', desc: 'Type naturally — "best laptop under ₹70k for AI/ML with 16GB RAM"' },
  { n: '02', title: 'AI agents analyse', desc: 'Intent extraction → search → review analysis → price intelligence → ranking' },
  { n: '03', title: 'Get ranked results', desc: 'Products ranked by preference match, value, quality and trust — with explanations' },
  { n: '04', title: 'Make confident decisions', desc: 'See buy/wait advice, price trends, sustainability scores and review summaries' },
];

export default function Home() {
  const [query, setQuery] = useState('');
  const router = useRouter();

  const go = (q = query) => {
    if (q.trim()) router.push(`/search?q=${encodeURIComponent(q.trim())}`);
  };

  return (
    <div style={{ minHeight: 'calc(100vh - 60px)', background: 'var(--bg)' }}>

      {/* Hero */}
      <section style={{
        position: 'relative', overflow: 'hidden',
        padding: '88px 24px 80px',
        background: 'var(--hero-bg)',
      }}>
        {/* Background glow */}
        <div style={{
          position: 'absolute', top: -120, left: '50%', transform: 'translateX(-50%)',
          width: 800, height: 400,
          background: 'radial-gradient(ellipse, rgba(99,102,241,0.12) 0%, transparent 70%)',
          pointerEvents: 'none',
        }} />
        <div style={{
          position: 'absolute', bottom: 0, left: '50%', transform: 'translateX(-50%)',
          width: '100%', height: 1,
          background: 'linear-gradient(90deg, transparent, rgba(99,102,241,0.3), transparent)',
        }} />

        <div style={{ maxWidth: 780, margin: '0 auto', textAlign: 'center', position: 'relative' }}>
          {/* Pill badge */}
          <div style={{
            display: 'inline-flex', alignItems: 'center', gap: 8, marginBottom: 28,
            background: 'rgba(99,102,241,0.1)', border: '1px solid rgba(99,102,241,0.25)',
            padding: '6px 16px', borderRadius: 20,
          }}>
            <span style={{
              width: 6, height: 6, borderRadius: '50%', background: '#22c55e',
              boxShadow: '0 0 8px #22c55e',
            }} />
            <span style={{ fontSize: 12, fontWeight: 600, color: 'var(--accent2)', letterSpacing: '0.3px' }}>
              Powered by IBM watsonx.ai
            </span>
          </div>

          <h1 style={{
            fontSize: 'clamp(36px, 6vw, 64px)',
            fontWeight: 900, letterSpacing: '-1.5px',
            lineHeight: 1.1, color: 'var(--text)',
            marginBottom: 20,
          }}>
            Shop Smarter<br />
            <span style={{
              background: 'linear-gradient(135deg, #818cf8 0%, #a855f7 50%, #ec4899 100%)',
              WebkitBackgroundClip: 'text', WebkitTextFillColor: 'transparent', backgroundClip: 'text',
            }}>with AI Intelligence</span>
          </h1>

          <p style={{
            fontSize: 18, color: 'var(--text2)',
            maxWidth: 560, margin: '0 auto 44px',
            lineHeight: 1.65, fontWeight: 400,
          }}>
            Your intelligent shopping companion that searches, compares, analyses reviews
            and tells you the exact right time to buy.
          </p>

          {/* Hero search */}
          <div style={{
            maxWidth: 580, margin: '0 auto 28px',
            background: 'var(--chip-bg)',
            border: '1px solid var(--border2)',
            borderRadius: 14, padding: 6, display: 'flex', gap: 6,
            boxShadow: '0 8px 48px rgba(0,0,0,0.4)',
          }}>
            <input
              value={query}
              onChange={e => setQuery(e.target.value)}
              onKeyDown={e => e.key === 'Enter' && go()}
              placeholder="Describe what you're looking for…"
              style={{
                flex: 1, padding: '12px 16px',
                background: 'transparent', border: 'none', outline: 'none',
                fontSize: 15, color: 'var(--text)',
              }}
            />
            <button onClick={() => go()} style={{
              padding: '12px 28px', borderRadius: 10,
              background: 'linear-gradient(135deg, #6366f1, #818cf8)',
              color: 'white', border: 'none', fontSize: 14, fontWeight: 700,
              cursor: 'pointer', whiteSpace: 'nowrap',
              boxShadow: '0 0 24px rgba(99,102,241,0.4)',
              transition: 'all 0.15s',
            }}
            onMouseEnter={e => { e.currentTarget.style.transform = 'translateY(-1px)'; e.currentTarget.style.boxShadow = '0 0 32px rgba(99,102,241,0.5)'; }}
            onMouseLeave={e => { e.currentTarget.style.transform = 'none'; e.currentTarget.style.boxShadow = '0 0 24px rgba(99,102,241,0.4)'; }}
            >
              Search →
            </button>
          </div>

          {/* Quick searches */}
          <div style={{ display: 'flex', justifyContent: 'center', flexWrap: 'wrap', gap: 8 }}>
            {QUICK_SEARCHES.map(q => (
              <button key={q} onClick={() => go(q)} style={{
                padding: '6px 14px', borderRadius: 20, cursor: 'pointer', fontSize: 12, fontWeight: 500,
                background: 'var(--input-bg)', color: 'var(--text2)',
                border: '1px solid var(--border)', transition: 'all 0.15s',
              }}
              onMouseEnter={e => { e.currentTarget.style.borderColor = 'rgba(99,102,241,0.4)'; e.currentTarget.style.color = '#818cf8'; }}
              onMouseLeave={e => { e.currentTarget.style.borderColor = 'var(--border)'; e.currentTarget.style.color = 'var(--text2)'; }}
              >{q}</button>
            ))}
          </div>

          {/* CTAs */}
          <div style={{ display: 'flex', justifyContent: 'center', gap: 12, marginTop: 36, flexWrap: 'wrap' }}>
            {[
              { href: '/search', label: '⌕  Text Search', primary: true },
              { href: '/search?mode=image', label: '📷  Image Search', primary: false },
              { href: '/search?mode=voice', label: '🎤  Voice Search', primary: false },
            ].map(cta => (
              <Link key={cta.href} href={cta.href} style={{
                padding: '11px 24px', borderRadius: 10, fontSize: 14, fontWeight: 600,
                background: cta.primary ? 'rgba(99,102,241,0.9)' : 'var(--border)',
                color: cta.primary ? 'white' : 'var(--text)',
                border: cta.primary ? 'none' : '1px solid var(--border2)',
                textDecoration: 'none', transition: 'all 0.15s',
                boxShadow: cta.primary ? '0 0 24px rgba(99,102,241,0.35)' : 'none',
              }}
              onMouseEnter={e => { e.currentTarget.style.transform = 'translateY(-1px)'; }}
              onMouseLeave={e => { e.currentTarget.style.transform = 'none'; }}
              >{cta.label}</Link>
            ))}
          </div>
        </div>
      </section>

      {/* How it works */}
      <section style={{ padding: '72px 24px', borderBottom: '1px solid var(--border)' }}>
        <div style={{ maxWidth: 960, margin: '0 auto' }}>
          <div style={{ textAlign: 'center', marginBottom: 48 }}>
            <p style={{ fontSize: 11, fontWeight: 700, letterSpacing: '1.5px', color: 'var(--accent2)', textTransform: 'uppercase', marginBottom: 10 }}>HOW IT WORKS</p>
            <h2 style={{ fontSize: 30, fontWeight: 800, letterSpacing: '-0.5px', color: 'var(--text)' }}>From search to decision in seconds</h2>
          </div>
          <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(210px, 1fr))', gap: 20 }}>
            {STEPS.map((s, i) => (
              <div key={s.n} style={{
                padding: '24px 22px', borderRadius: 14,
                background: 'var(--card-bg)', border: '1px solid var(--border)',
                position: 'relative', overflow: 'hidden',
              }}>
                <div style={{
                  position: 'absolute', top: -8, right: -8,
                  fontSize: 64, fontWeight: 900, color: 'var(--border)',
                  lineHeight: 1, pointerEvents: 'none',
                }}>{s.n}</div>
                <div style={{
                  width: 32, height: 32, borderRadius: 8, marginBottom: 14,
                  background: `rgba(99,102,241,${0.15 + i * 0.05})`,
                  border: '1px solid rgba(99,102,241,0.25)',
                  display: 'flex', alignItems: 'center', justifyContent: 'center',
                  fontSize: 13, fontWeight: 800, color: 'var(--accent2)',
                }}>{String(i + 1).padStart(2, '0')}</div>
                <h3 style={{ fontSize: 15, fontWeight: 700, color: 'var(--text)', marginBottom: 8, letterSpacing: '-0.2px' }}>{s.title}</h3>
                <p style={{ fontSize: 13, color: 'var(--text2)', lineHeight: 1.55 }}>{s.desc}</p>
              </div>
            ))}
          </div>
        </div>
      </section>

      {/* Features */}
      <section style={{ padding: '72px 24px', borderBottom: '1px solid var(--border)' }}>
        <div style={{ maxWidth: 1040, margin: '0 auto' }}>
          <div style={{ textAlign: 'center', marginBottom: 48 }}>
            <p style={{ fontSize: 11, fontWeight: 700, letterSpacing: '1.5px', color: 'var(--accent2)', textTransform: 'uppercase', marginBottom: 10 }}>CAPABILITIES</p>
            <h2 style={{ fontSize: 30, fontWeight: 800, letterSpacing: '-0.5px', color: 'var(--text)' }}>Everything you need to decide confidently</h2>
          </div>
          <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(290px, 1fr))', gap: 16 }}>
            {FEATURES.map(f => (
              <div key={f.title} style={{
                padding: '22px 22px', borderRadius: 14,
                background: 'var(--card-bg)', border: '1px solid var(--border)',
                transition: 'all 0.2s',
              }}
              onMouseEnter={e => { e.currentTarget.style.borderColor = 'var(--border2)'; e.currentTarget.style.transform = 'translateY(-2px)'; }}
              onMouseLeave={e => { e.currentTarget.style.borderColor = 'var(--border)'; e.currentTarget.style.transform = 'none'; }}
              >
                <div style={{
                  width: 40, height: 40, borderRadius: 10, marginBottom: 14,
                  background: `${f.color}18`, border: `1px solid ${f.color}30`,
                  display: 'flex', alignItems: 'center', justifyContent: 'center', fontSize: 20,
                }}>{f.icon}</div>
                <h3 style={{ fontSize: 15, fontWeight: 700, color: 'var(--text)', marginBottom: 8, letterSpacing: '-0.2px' }}>{f.title}</h3>
                <p style={{ fontSize: 13, color: 'var(--text2)', lineHeight: 1.6 }}>{f.desc}</p>
              </div>
            ))}
          </div>
        </div>
      </section>

      {/* CTA */}
      <section style={{ padding: '72px 24px' }}>
        <div style={{
          maxWidth: 680, margin: '0 auto', textAlign: 'center',
          padding: '56px 40px',
          background: 'linear-gradient(135deg, rgba(99,102,241,0.08), rgba(168,85,247,0.08))',
          border: '1px solid rgba(99,102,241,0.2)', borderRadius: 20,
          position: 'relative', overflow: 'hidden',
        }}>
          <div style={{
            position: 'absolute', top: -40, right: -40,
            width: 200, height: 200,
            background: 'radial-gradient(circle, rgba(99,102,241,0.15) 0%, transparent 70%)',
            pointerEvents: 'none',
          }} />
          <h2 style={{ fontSize: 28, fontWeight: 800, letterSpacing: '-0.5px', color: 'var(--text)', marginBottom: 12 }}>
            Start shopping smarter
          </h2>
          <p style={{ fontSize: 15, color: 'var(--text2)', marginBottom: 32, lineHeight: 1.6 }}>
            Tell IntelliShop AI what you need. Get ranked recommendations with explanations, price intelligence and buy/wait advice.
          </p>
          <div style={{ display: 'flex', justifyContent: 'center', gap: 12, flexWrap: 'wrap' }}>
            <Link href="/search" style={{
              padding: '13px 32px', borderRadius: 10, fontSize: 15, fontWeight: 700,
              background: 'linear-gradient(135deg, #6366f1, #818cf8)',
              color: 'white', textDecoration: 'none',
              boxShadow: '0 0 32px rgba(99,102,241,0.4)',
              transition: 'all 0.15s',
            }}
            onMouseEnter={e => { e.currentTarget.style.transform = 'translateY(-1px)'; e.currentTarget.style.boxShadow = '0 0 40px rgba(99,102,241,0.5)'; }}
            onMouseLeave={e => { e.currentTarget.style.transform = 'none'; e.currentTarget.style.boxShadow = '0 0 32px rgba(99,102,241,0.4)'; }}
            >Start Shopping →</Link>
            <Link href="/dashboard" style={{
              padding: '13px 28px', borderRadius: 10, fontSize: 15, fontWeight: 600,
              background: 'var(--chip-bg)', color: 'var(--text)',
              border: '1px solid var(--border2)', textDecoration: 'none', transition: 'all 0.15s',
            }}>View Dashboard</Link>
          </div>
        </div>
      </section>
    </div>
  );
}
