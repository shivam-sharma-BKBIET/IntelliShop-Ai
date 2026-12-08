import { useState, useEffect, useRef } from 'react';
import { useRouter } from 'next/router';
import Link from 'next/link';
import { getRecommendations, imageSearch, voiceSearch, getSuggestions } from '../services/api';
import { BrandLogo } from '../components/BrandLogo';

type Product = {
  id: string; product_name: string; brand: string; category: string;
  price: number; currency: string; original_price: number; discount: number;
  rating: number; review_count: number; availability: string;
  specifications: Record<string, string>;
  review_trust_score: number; value_score: number; trend_score: number;
  data_confidence: number; source: string; source_url: string;
  sustainability: Record<string, boolean>;
};
type Recommendation = {
  product: Product; rank: number; final_score: number;
  preference_match: number; spec_match: number; value_score: number;
  quality_score: number; buy_recommendation: string; buy_confidence: number;
  buy_reason: string;
  explanation: { why: string[]; trade_offs: string[]; confidence: number };
  trend_indicator: string; label: string;
};

const BUY_CONFIG: Record<string, { color: string; bg: string; border: string; label: string; icon: string }> = {
  BUY_NOW:   { color: '#22c55e', bg: 'rgba(34,197,94,0.1)',   border: 'rgba(34,197,94,0.25)',   label: 'Buy Now',   icon: '✓' },
  WAIT:      { color: '#f59e0b', bg: 'rgba(245,158,11,0.1)',  border: 'rgba(245,158,11,0.25)',  label: 'Wait',      icon: '⏳' },
  MONITOR:   { color: 'var(--accent2)', bg: 'rgba(99,102,241,0.1)',  border: 'rgba(99,102,241,0.25)',  label: 'Monitor',   icon: '◉' },
  BUY_BELOW: { color: '#a855f7', bg: 'rgba(168,85,247,0.1)',  border: 'rgba(168,85,247,0.25)',  label: 'Buy Below', icon: '🎯' },
};
const TREND_CONFIG: Record<string, { label: string; color: string }> = {
  TRENDING: { label: '🔥 Trending', color: '#ef4444' },
  RISING:   { label: '📈 Rising',   color: '#f59e0b' },
  STABLE:   { label: '→ Stable',    color: 'var(--accent2)' },
  DECLINING:{ label: '↓ Declining', color: '#6b7280' },
};

function ScoreRing({ value, color, label }: { value: number; color: string; label: string }) {
  const r = 18; const c = 2 * Math.PI * r;
  const pct = Math.max(0, Math.min(100, value));
  return (
    <div style={{ display: 'flex', flexDirection: 'column', alignItems: 'center', gap: 4 }}>
      <svg width={44} height={44} style={{ transform: 'rotate(-90deg)' }}>
        <circle cx={22} cy={22} r={r} fill="none" stroke="var(--border)" strokeWidth={3} />
        <circle cx={22} cy={22} r={r} fill="none" stroke={color} strokeWidth={3}
          strokeDasharray={`${(pct / 100) * c} ${c}`}
          strokeLinecap="round" style={{ transition: 'stroke-dasharray 0.8s cubic-bezier(0.4,0,0.2,1)' }} />
      </svg>
      <div style={{ marginTop: -34, width: 44, textAlign: 'center', fontSize: 12, fontWeight: 700, color }}>{pct.toFixed(0)}</div>
      <div style={{ fontSize: 10, color: 'var(--text2)', fontWeight: 500 }}>{label}</div>
    </div>
  );
}

function ProductCard({ rec, onSelect, selected, idx }: {
  rec: Recommendation; onSelect: (id: string) => void; selected: boolean; idx: number;
}) {
  const p = rec.product;
  const buy = BUY_CONFIG[rec.buy_recommendation] || BUY_CONFIG.MONITOR;
  const trend = TREND_CONFIG[rec.trend_indicator] || TREND_CONFIG.STABLE;
  const fp = (n?: number | null) => (n != null ? `₹${Number(n).toLocaleString('en-IN')}` : '—');
  const [expanded, setExpanded] = useState(idx === 0);

  return (
    <div className="animate-fade" style={{
      animationDelay: `${idx * 80}ms`,
      background: 'var(--card-bg)',
      border: selected ? '1px solid rgba(99,102,241,0.6)' : '1px solid var(--border)',
      borderRadius: 16,
      overflow: 'hidden',
      transition: 'all 0.25s cubic-bezier(0.4,0,0.2,1)',
      boxShadow: selected ? '0 0 0 3px rgba(99,102,241,0.15), var(--shadow)' : 'var(--shadow)',
      position: 'relative',
    }}>
      {/* Top accent line */}
      {rec.label && (
        <div style={{
          height: 2,
          background: rec.rank === 1
            ? 'linear-gradient(90deg, #6366f1, #a855f7)'
            : rec.rank === 2
            ? 'linear-gradient(90deg, #22c55e, #10b981)'
            : 'linear-gradient(90deg, #f59e0b, #ef4444)',
        }} />
      )}

      <div style={{ padding: '18px 18px' }}>
        {/* Header row */}
        <div className="card-header-row">
          <div style={{ flex: 1, minWidth: 0 }}>
            {rec.label && (
              <span style={{
                display: 'inline-block', marginBottom: 8,
                fontSize: 10, fontWeight: 700, letterSpacing: '0.8px',
                color: rec.rank === 1 ? '#818cf8' : rec.rank === 2 ? '#22c55e' : '#f59e0b',
                textTransform: 'uppercase',
              }}>
                {rec.rank === 1 ? '✦ ' : ''}
                {rec.label}
              </span>
            )}
            <h3 style={{ fontSize: 16, fontWeight: 700, color: 'var(--text)', margin: '0 0 5px', lineHeight: 1.35, letterSpacing: '-0.3px' }}>
              {p.product_name}
            </h3>
            <div style={{ display: 'flex', alignItems: 'center', gap: 8, flexWrap: 'wrap' }}>
              <span style={{ fontSize: 12, color: 'var(--text2)', fontWeight: 500 }}>{p.brand}</span>
              <span style={{ width: 3, height: 3, borderRadius: '50%', background: 'var(--border2)' }} />
              <span style={{ fontSize: 11, color: 'var(--text3)', textTransform: 'uppercase', letterSpacing: '0.5px' }}>{p.category}</span>
              {p.source && (
                <span style={{
                  fontSize: 11, fontWeight: 600, color: 'var(--green)',
                  padding: '1px 7px', borderRadius: 10,
                  background: 'var(--green-bg)',
                }}>Live: {p.source}</span>
              )}
              <span style={{
                fontSize: 11, fontWeight: 600, color: trend.color,
                padding: '1px 7px', borderRadius: 10,
                background: `${trend.color}18`,
              }}>{trend.label}</span>
            </div>
          </div>

          {/* Price block */}
          <div className="card-price-block">
            <div style={{ fontSize: 24, fontWeight: 800, color: 'var(--text)', letterSpacing: '-0.5px', lineHeight: 1 }}>
              {fp(p.price)}
            </div>
            {p.original_price > p.price && (
              <div style={{ marginTop: 4, display: 'flex', alignItems: 'center', gap: 6, flexWrap: 'wrap' }}>
                <span style={{ fontSize: 12, color: 'var(--text3)', textDecoration: 'line-through' }}>{fp(p.original_price)}</span>
                <span style={{ fontSize: 11, fontWeight: 700, color: 'var(--green)', background: 'var(--green-bg)', padding: '1px 6px', borderRadius: 6 }}>
                  {p.discount?.toFixed(0)}% off
                </span>
              </div>
            )}
            <div style={{ marginTop: 5, fontSize: 12, color: 'var(--text2)' }}>
              ⭐ {p.rating}/5 · {p.review_count?.toLocaleString()} reviews
            </div>
          </div>
        </div>

        {/* Buy recommendation banner */}
        <div style={{
          display: 'flex', alignItems: 'center', gap: 10, flexWrap: 'wrap',
          background: buy.bg, border: `1px solid ${buy.border}`,
          borderRadius: 10, padding: '10px 14px', marginBottom: 14,
        }}>
          <span style={{
            width: 28, height: 28, borderRadius: 8,
            background: `${buy.color}25`, display: 'flex', alignItems: 'center', justifyContent: 'center',
            fontSize: 14, fontWeight: 700, color: buy.color, flexShrink: 0,
          }}>{buy.icon}</span>
          <div style={{ flex: 1, minWidth: 160 }}>
            <div style={{ fontSize: 12, fontWeight: 700, color: buy.color, letterSpacing: '0.3px' }}>
              {buy.label.toUpperCase()}
            </div>
            <div style={{ fontSize: 11, color: 'var(--text2)', marginTop: 1 }}>{rec.buy_reason}</div>
          </div>
          <div style={{ fontSize: 12, fontWeight: 700, color: buy.color, whiteSpace: 'nowrap' }}>
            {(rec.buy_confidence * 100).toFixed(0)}% confidence
          </div>
        </div>

        {/* Score rings */}
        <div style={{ display: 'flex', justifyContent: 'space-around', flexWrap: 'wrap', gap: 10, marginBottom: 16, padding: '4px 0' }}>
          <ScoreRing value={rec.preference_match} color="#818cf8" label="Match" />
          <ScoreRing value={rec.value_score} color="#22c55e" label="Value" />
          <ScoreRing value={rec.spec_match} color="#a855f7" label="Specs" />
          <ScoreRing value={rec.quality_score} color="#f59e0b" label="Quality" />
          {p.review_trust_score && <ScoreRing value={p.review_trust_score} color="#06b6d4" label="Trust" />}
        </div>

        {/* Explanation — expandable */}
        {rec.explanation?.why?.length > 0 && (
          <div style={{ marginBottom: 14 }}>
            <button
              onClick={() => setExpanded(!expanded)}
              style={{
                width: '100%', background: 'var(--surface2)', border: '1px solid var(--border)',
                borderRadius: 8, padding: '8px 12px', cursor: 'pointer',
                display: 'flex', justifyContent: 'space-between', alignItems: 'center',
                color: 'var(--text2)', fontSize: 12, fontWeight: 500,
              }}
            >
              <span>Why recommended</span>
              <span style={{ fontSize: 10, transition: 'transform 0.2s', transform: expanded ? 'rotate(180deg)' : 'none' }}>▼</span>
            </button>
            {expanded && (
              <div style={{ marginTop: 8, display: 'flex', flexDirection: 'column', gap: 5 }} className="animate-fade">
                {rec.explanation.why.slice(0, 4).map((w, i) => (
                  <div key={i} style={{
                    display: 'flex', alignItems: 'flex-start', gap: 8,
                    fontSize: 12, color: 'var(--text)',
                    background: 'rgba(34,197,94,0.06)', border: '1px solid rgba(34,197,94,0.12)',
                    borderRadius: 7, padding: '6px 10px',
                  }}>
                    <span style={{ color: '#22c55e', flexShrink: 0, marginTop: 1 }}>✓</span>
                    <span>{w}</span>
                  </div>
                ))}
                {rec.explanation.trade_offs?.slice(0, 2).map((t, i) => (
                  <div key={i} style={{
                    display: 'flex', alignItems: 'flex-start', gap: 8,
                    fontSize: 12, color: 'var(--text)',
                    background: 'var(--amber-bg)', border: '1px solid rgba(245,158,11,0.22)',
                    borderRadius: 7, padding: '6px 10px',
                  }}>
                    <span style={{ color: '#f59e0b', flexShrink: 0, marginTop: 1 }}>△</span>
                    <span>{t}</span>
                  </div>
                ))}
              </div>
            )}
          </div>
        )}

        {/* Actions */}
        <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap' }}>
          <button onClick={() => onSelect(p.id)} style={{
            flex: '1 1 110px', padding: '10px 12px', borderRadius: 8, cursor: 'pointer', fontSize: 12.5, fontWeight: 600,
            background: selected ? 'var(--accent-soft)' : 'var(--chip-bg)',
            color: selected ? 'var(--accent2)' : 'var(--text2)',
            border: selected ? '1px solid rgba(99,102,241,0.4)' : '1px solid var(--border)',
            transition: 'all 0.15s',
          }}>
            {selected ? '✓ Selected' : '⇄ Compare'}
          </button>
          <Link href={`/product/${p.id}`} style={{
            flex: '2 1 180px', padding: '10px 12px', borderRadius: 8,
            background: 'rgba(99,102,241,0.9)', color: 'white',
            textDecoration: 'none', fontSize: 12.5, fontWeight: 600,
            textAlign: 'center', transition: 'all 0.15s',
            boxShadow: '0 0 16px rgba(99,102,241,0.3)',
          }}
          onMouseEnter={e => { e.currentTarget.style.background = '#818cf8'; }}
          onMouseLeave={e => { e.currentTarget.style.background = 'rgba(99,102,241,0.9)'; }}
          >
            Select &amp; Check Store Prices →
          </Link>
        </div>
      </div>
    </div>
  );
}

const QUICK_SEARCHES = [
  "Best laptop under ₹70,000 for AI/ML",
  "Apple iPhone 17 Pro",
  "Samsung Galaxy S26 Ultra",
  "Sony WH-1000XM5 headphones",
  "Nike running shoes",
];

export default function SearchPage() {
  const router = useRouter();
  const [query, setQuery] = useState('');
  const [mode, setMode] = useState<'text' | 'image' | 'voice'>('text');
  const [loading, setLoading] = useState(false);
  const [results, setResults] = useState<Recommendation[]>([]);
  const [intent, setIntent] = useState<Record<string, unknown> | null>(null);
  const [error, setError] = useState('');
  const [selectedIds, setSelectedIds] = useState<string[]>([]);
  const [imageFile, setImageFile] = useState<File | null>(null);
  const [imagePreview, setImagePreview] = useState<string | null>(null);
  const [imageHint, setImageHint] = useState('');
  const [detectedImageLabel, setDetectedImageLabel] = useState('');
  const [dragActive, setDragActive] = useState(false);
  const [voiceActive, setVoiceActive] = useState(false);
  const [voiceText, setVoiceText] = useState('');
  const [voiceFallback, setVoiceFallback] = useState(false);
  const [searched, setSearched] = useState(false);
  const [slowWait, setSlowWait] = useState(false);
  const [suggestions, setSuggestions] = useState<string[]>([]);
  const fileRef = useRef<HTMLInputElement>(null);
  const inputRef = useRef<HTMLInputElement>(null);
  const voiceInputRef = useRef<HTMLInputElement>(null);
  const voiceRecRef = useRef<{ stop: () => void } | null>(null);
  const userTypedRef = useRef(false);

  useEffect(() => {
    return () => {
      if (imagePreview) URL.revokeObjectURL(imagePreview);
    };
  }, [imagePreview]);

  useEffect(() => {
    return () => {
      try { voiceRecRef.current?.stop(); } catch { /* ignore */ }
    };
  }, []);

  useEffect(() => {
    if (!loading) {
      setSlowWait(false);
      return;
    }
    const timer = setTimeout(() => setSlowWait(true), 4000);
    return () => clearTimeout(timer);
  }, [loading]);

  useEffect(() => {
    if (!router.isReady) return;
    const q = router.query.q as string;
    const m = router.query.mode as 'text' | 'image' | 'voice';
    if (m === 'text' || m === 'image' || m === 'voice') setMode(m);
    if (q) { userTypedRef.current = false; setQuery(q); runSearch(q, undefined, m || 'text'); }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [router.isReady, router.query]);

  useEffect(() => {
    if (mode !== 'text' || !userTypedRef.current || query.trim().length < 2) {
      setSuggestions([]);
      return;
    }
    const t = setTimeout(() => {
      getSuggestions(query.trim()).then(setSuggestions).catch(() => setSuggestions([]));
    }, 220);
    return () => clearTimeout(t);
  }, [query, mode]);

  const switchMode = (m: 'text' | 'image' | 'voice') => {
    try { voiceRecRef.current?.stop(); } catch { /* ignore */ }
    voiceRecRef.current = null;
    setMode(m);
    setError('');
    setSuggestions([]);
    setVoiceActive(false);
  };

  const selectImageFile = (f: File, autoRun = true) => {
    const validTypes = ['image/jpeg', 'image/jpg', 'image/png', 'image/webp'];
    if (!validTypes.includes(f.type) && !/\.(jpe?g|png|webp)$/i.test(f.name)) {
      setError('Please upload a JPEG, PNG, or WebP image (max 5MB).');
      return;
    }
    if (f.size > 5 * 1024 * 1024) {
      setError('Image exceeds the 5MB size limit.');
      return;
    }
    if (imagePreview) URL.revokeObjectURL(imagePreview);
    setImageFile(f);
    setImagePreview(URL.createObjectURL(f));
    setDetectedImageLabel('');
    setError('');
    if (autoRun) runSearch(imageHint, f, 'image');
  };

  const runSearch = async (q?: string, imgFile?: File, activeMode?: 'text' | 'image' | 'voice') => {
    const useMode = activeMode || mode;
    setError('');
    setSuggestions([]);

    if (useMode === 'image') {
      const targetFile = imgFile || imageFile;
      const hint = (q !== undefined ? q : imageHint).trim();
      if (!targetFile && !hint) {
        setError('Please drop/upload a product image or enter a short description.');
        return;
      }
      setLoading(true); setResults([]); setSearched(true); setDetectedImageLabel('');
      try {
        let resolvedQ = hint;
        let detectedBrands: string[] | undefined;
        if (targetFile) {
          const imgRes = await imageSearch(targetFile, hint || undefined);
          resolvedQ = imgRes.query || hint || '';
          if (!resolvedQ) {
            setError('Could not reliably identify the product from this image. Please add a short description.');
            return;
          }
          setDetectedImageLabel(resolvedQ);
          if (Array.isArray(imgRes.intent?.brands) && imgRes.intent.brands.length > 0) {
            detectedBrands = imgRes.intent.brands;
          }
          const budgetMatch = hint.match(/(?:under|below|within|upto|around|budget|₹|rs\.?|inr)\s*\d[\d,]*(?:\.\d+)?\s*(?:k|lakh|lac)?\b/i);
          if (budgetMatch && !/(?:under|below|within|upto|₹|rs\.?|inr|\d+k|\blakh\b)/i.test(resolvedQ)) {
            resolvedQ = `${resolvedQ} ${budgetMatch[0]}`;
          }
        }
        const data = await getRecommendations(
          resolvedQ,
          detectedBrands ? { brands: detectedBrands } : undefined,
          5,
        );
        setResults(data.recommendations || []);
        setIntent(data.intent || null);
      } catch (e: unknown) {
        const msg = (e as { response?: { data?: { detail?: string } } })?.response?.data?.detail
          || 'Image search failed. Please check the image format or add a description.';
        setError(msg);
      } finally {
        setLoading(false);
      }
      return;
    }

    if (useMode === 'voice') {
      const transcript = (q !== undefined ? q : voiceText).trim();
      if (!transcript) {
        if (!voiceFallback) startVoice();
        else setError('Please enter or dictate what product you are looking for.');
        return;
      }
      setLoading(true); setResults([]); setSearched(true);
      try {
        const voiceRes = await voiceSearch(transcript);
        const resolvedQ = voiceRes.query || transcript;
        const data = await getRecommendations(resolvedQ, undefined, 5);
        setResults(data.recommendations || []);
        setIntent(data.intent || null);
      } catch (e: unknown) {
        const msg = (e as { response?: { data?: { detail?: string } } })?.response?.data?.detail
          || 'Voice search failed. Please try again.';
        setError(msg);
      } finally {
        setLoading(false);
      }
      return;
    }

    const searchQ = (q !== undefined ? q : query).trim();
    if (!searchQ) return;
    setLoading(true); setResults([]); setSearched(true);
    try {
      const data = await getRecommendations(searchQ, undefined, 5);
      setResults(data.recommendations || []);
      setIntent(data.intent || null);
    } catch (e: unknown) {
      const msg = (e as { response?: { data?: { detail?: string } } })?.response?.data?.detail
        || 'Search failed. Please try again.';
      setError(msg);
    } finally {
      setLoading(false);
    }
  };

  const startVoice = () => {
    if (typeof window === 'undefined') return;
    const SR = (window as unknown as { webkitSpeechRecognition?: unknown }).webkitSpeechRecognition ||
               (window as unknown as { SpeechRecognition?: unknown }).SpeechRecognition;
    if (!SR) {
      setVoiceFallback(true);
      setError('Built-in browser speech recognition is not supported in this browser. Type or use OS dictation (Win+H) below.');
      setTimeout(() => voiceInputRef.current?.focus(), 50);
      return;
    }
    type SRI = {
      lang: string; continuous: boolean; interimResults: boolean; maxAlternatives: number;
      start: () => void; stop: () => void;
      onresult: (e: { results: { transcript: string }[][] }) => void;
      onerror: (e: { error: string }) => void; onend: () => void;
    };
    const rec = new (SR as new () => SRI)();
    rec.lang = 'en-IN'; rec.continuous = false; rec.interimResults = false; rec.maxAlternatives = 1;
    voiceRecRef.current = rec;
    setVoiceActive(true); setError('');
    rec.onresult = (e) => {
      const t = e.results[0][0].transcript;
      setVoiceText(t);
      setVoiceActive(false);
      runSearch(t, undefined, 'voice');
    };
    rec.onerror = (e) => {
      setVoiceActive(false);
      if (e.error === 'network' || e.error === 'service-not-allowed' || e.error === 'audio-capture') {
        setVoiceFallback(true);
        setError('This browser blocked cloud Speech-to-Text (common in Brave). Use Chrome/Edge for live mic, or dictate/type your voice query below:');
        setTimeout(() => voiceInputRef.current?.focus(), 50);
        return;
      }
      const msgs: Record<string, string> = {
        'not-allowed': 'Microphone permission denied. Allow microphone access or type/dictate your query below.',
        'no-speech': 'No speech detected. Click the mic and speak clearly, or type below.',
      };
      if (e.error === 'not-allowed') setVoiceFallback(true);
      setError(msgs[e.error] || 'Voice recognition unavailable. Type or dictate your query below.');
    };
    rec.onend = () => setVoiceActive(false);
    try { rec.start(); } catch {
      setVoiceActive(false);
      setVoiceFallback(true);
      setError('Could not start browser microphone. Type or dictate your query below.');
    }
  };

  const toggleSelect = (id: string) =>
    setSelectedIds(prev => prev.includes(id) ? prev.filter(x => x !== id) : prev.length < 5 ? [...prev, id] : prev);

  const modes = [
    { key: 'text' as const,  label: 'Text',  icon: '⌨' },
    { key: 'image' as const, label: 'Image', icon: '📷' },
    { key: 'voice' as const, label: 'Voice', icon: '🎤' },
  ];

  return (
    <div style={{ minHeight: 'calc(100vh - 60px)', background: 'var(--bg)' }}>
      {/* Search header */}
      <div style={{
        borderBottom: '1px solid var(--border)',
        background: 'var(--hero-bg)',
        padding: '24px 0 20px',
      }}>
        <div className="page-container-narrow" style={{ paddingTop: 0, paddingBottom: 0 }}>
          <div style={{ marginBottom: 18 }}>
            <h1 style={{ fontSize: 'clamp(22px, 5vw, 26px)', fontWeight: 800, color: 'var(--text)', letterSpacing: '-0.5px', marginBottom: 4 }}>
              AI Shopping Search
            </h1>
            <p style={{ fontSize: 13, color: 'var(--text2)', fontWeight: 400 }}>
              Powered by IBM watsonx.ai · Intent extraction + Agentic recommendation
            </p>
          </div>

          {/* Mode selector */}
          <div style={{
            display: 'inline-flex', flexWrap: 'wrap', maxWidth: '100%', background: 'var(--chip-bg)',
            border: '1px solid var(--border)', borderRadius: 10, padding: 3,
            marginBottom: 14, gap: 2,
          }}>
            {modes.map(m => (
              <button key={m.key} onClick={() => switchMode(m.key)} style={{
                padding: '7px 16px', borderRadius: 8, cursor: 'pointer', fontSize: 13, fontWeight: 600,
                background: mode === m.key ? 'rgba(99,102,241,0.9)' : 'transparent',
                color: mode === m.key ? 'white' : 'var(--text2)',
                border: 'none', transition: 'all 0.15s',
                boxShadow: mode === m.key ? '0 0 16px rgba(99,102,241,0.3)' : 'none',
              }}>
                {m.icon} {m.label}
              </button>
            ))}
          </div>

          {/* Search bar */}
          <div className="search-bar-row">
            {mode === 'text' && (
              <div style={{ flex: 1, position: 'relative' }}>
                <span style={{
                  position: 'absolute', left: 14, top: '50%', transform: 'translateY(-50%)',
                  color: 'var(--text3)', fontSize: 16, pointerEvents: 'none',
                }}>⌕</span>
                <input
                  ref={inputRef}
                  value={query}
                  onChange={e => { userTypedRef.current = true; setQuery(e.target.value); }}
                  onKeyDown={e => e.key === 'Enter' && runSearch()}
                  placeholder="e.g. Best laptop under ₹70,000 for AI/ML with 16GB RAM..."
                  style={{
                    width: '100%', padding: '13px 16px 13px 40px',
                    background: 'var(--input-bg)',
                    border: '1px solid var(--border2)',
                    borderRadius: 10, fontSize: 14, color: 'var(--text)', outline: 'none',
                    transition: 'all 0.15s',
                  }}
                  onFocus={e => {
                    e.currentTarget.style.borderColor = 'rgba(99,102,241,0.6)';
                    e.currentTarget.style.boxShadow = '0 0 0 3px rgba(99,102,241,0.12)';
                  }}
                  onBlur={e => {
                    e.currentTarget.style.borderColor = 'var(--border2)';
                    e.currentTarget.style.boxShadow = 'none';
                  }}
                />
              </div>
            )}
            {mode === 'image' && (
              <div style={{ flex: 1, display: 'flex', flexDirection: 'column', gap: 8 }}>
                <input ref={fileRef} type="file" accept="image/jpeg,image/png,image/webp"
                  style={{ display: 'none' }}
                  onChange={e => { const f = e.target.files?.[0]; if (f) selectImageFile(f, true); }}
                />
                <div
                  onClick={() => fileRef.current?.click()}
                  onDragOver={e => { e.preventDefault(); setDragActive(true); }}
                  onDragLeave={() => setDragActive(false)}
                  onDrop={e => {
                    e.preventDefault();
                    setDragActive(false);
                    const f = e.dataTransfer.files?.[0];
                    if (f) selectImageFile(f, true);
                  }}
                  style={{
                    padding: '10px 14px',
                    border: dragActive ? '1.5px dashed #818cf8' : '1.5px dashed rgba(99,102,241,0.4)',
                    borderRadius: 10,
                    background: dragActive ? 'rgba(99,102,241,0.14)' : 'rgba(99,102,241,0.06)',
                    cursor: 'pointer', fontSize: 13, color: imageFile ? '#c7d2fe' : 'var(--text2)',
                    transition: 'all 0.15s', fontWeight: 500,
                    display: 'flex', alignItems: 'center', justifyContent: 'space-between', gap: 10,
                  }}
                >
                  <div style={{ display: 'flex', alignItems: 'center', gap: 10, minWidth: 0 }}>
                    {imagePreview && (
                      <img src={imagePreview} alt="Preview" style={{
                        width: 34, height: 34, borderRadius: 6, objectFit: 'cover',
                        border: '1px solid rgba(255,255,255,0.15)', flexShrink: 0,
                      }} />
                    )}
                    <span style={{ overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>
                      {imageFile ? `📷 ${imageFile.name}` : '📷  Drop or click to upload a product image (JPEG/PNG/WebP, max 5MB)'}
                    </span>
                  </div>
                  {imageFile && (
                    <button
                      type="button"
                      onClick={e => {
                        e.stopPropagation();
                        setImageFile(null);
                        setImagePreview(null);
                        setDetectedImageLabel('');
                        if (fileRef.current) fileRef.current.value = '';
                      }}
                      style={{
                        background: 'var(--chip-bg)', border: 'none', color: 'var(--accent-text)',
                        borderRadius: 6, padding: '3px 8px', cursor: 'pointer', fontSize: 11, flexShrink: 0,
                      }}
                    >✕</button>
                  )}
                </div>
                <input
                  value={imageHint}
                  onChange={e => setImageHint(e.target.value)}
                  onKeyDown={e => e.key === 'Enter' && runSearch(undefined, undefined, 'image')}
                  placeholder="Optional product clue (e.g. Nike shoes, Sony headphones, Dell laptop)..."
                  style={{
                    width: '100%', padding: '9px 12px',
                    background: 'var(--chip-bg)',
                    border: '1px solid var(--border)',
                    borderRadius: 8, fontSize: 12.5, color: 'var(--text)', outline: 'none',
                  }}
                />
              </div>
            )}
            {mode === 'voice' && (
              <div style={{ flex: 1, display: 'flex', flexDirection: 'column', gap: 8 }}>
                <div style={{ display: 'flex', gap: 8 }}>
                  <button onClick={startVoice} disabled={voiceActive} style={{
                    flex: 1, padding: '13px 16px', borderRadius: 10,
                    border: voiceActive ? '1.5px solid rgba(239,68,68,0.4)' : '1px solid var(--border2)',
                    background: voiceActive ? 'rgba(239,68,68,0.08)' : 'var(--chip-bg)',
                    cursor: voiceActive ? 'default' : 'pointer',
                    fontSize: 14, color: voiceActive ? '#ef4444' : 'var(--text)',
                    fontWeight: 500, transition: 'all 0.15s',
                    display: 'flex', alignItems: 'center', justifyContent: 'center', gap: 10,
                  }}>
                    {voiceActive ? (
                      <>
                        <span style={{ width: 8, height: 8, borderRadius: '50%', background: '#ef4444', animation: 'pulse-glow 1s infinite' }} />
                        Listening… speak now
                      </>
                    ) : (
                      <>🎤 {voiceText ? `"${voiceText}" (click to re-speak)` : 'Click to speak (or dictate below)'}</>
                    )}
                  </button>
                  {!voiceFallback && (
                    <button
                      type="button"
                      onClick={() => { setVoiceFallback(true); setTimeout(() => voiceInputRef.current?.focus(), 40); }}
                      style={{
                        padding: '0 12px', borderRadius: 10, cursor: 'pointer', fontSize: 12, fontWeight: 600,
                        background: 'var(--input-bg)', color: 'var(--text2)',
                        border: '1px solid var(--border)', whiteSpace: 'nowrap',
                      }}
                    >
                      ⌨ Type/Dictate
                    </button>
                  )}
                </div>
                {voiceFallback && (
                  <input
                    ref={voiceInputRef}
                    value={voiceText}
                    onChange={e => setVoiceText(e.target.value)}
                    onKeyDown={e => e.key === 'Enter' && runSearch(undefined, undefined, 'voice')}
                    placeholder="Dictate with Win+H or type your spoken query (e.g. best 5G phone under 25000)..."
                    style={{
                      width: '100%', padding: '10px 14px',
                      background: 'var(--input-bg)',
                      border: '1px solid rgba(99,102,241,0.35)',
                      borderRadius: 9, fontSize: 13, color: 'var(--text)', outline: 'none',
                    }}
                  />
                )}
              </div>
            )}
            <button onClick={() => runSearch()} disabled={loading} className="search-submit-btn" style={{
              borderRadius: 10, cursor: loading ? 'default' : 'pointer',
              background: loading ? 'rgba(99,102,241,0.4)' : 'rgba(99,102,241,0.9)',
              color: 'white', border: 'none', fontSize: 14, fontWeight: 700,
              boxShadow: loading ? 'none' : '0 0 24px rgba(99,102,241,0.4)',
              transition: 'all 0.15s', whiteSpace: 'nowrap',
              display: 'flex', alignItems: 'center', gap: 8,
            }}>
              {loading ? (
                <span style={{ width: 16, height: 16, border: '2px solid rgba(255,255,255,0.3)', borderTopColor: 'white', borderRadius: '50%', animation: 'spin 0.7s linear infinite', display: 'inline-block' }} />
              ) : (
                <span style={{ fontSize: 15, lineHeight: 1 }}>🔍</span>
              )}
              <span>{loading ? 'Searching…' : 'Search'}</span>
            </button>
          </div>

          {/* Autocomplete suggestions */}
          {mode === 'text' && suggestions.length > 0 && (
            <div style={{ display: 'flex', flexWrap: 'wrap', gap: 6, marginTop: 10 }}>
              {suggestions.map(s => (
                <button
                  key={s}
                  onClick={() => { setQuery(s); setSuggestions([]); runSearch(s, undefined, 'text'); }}
                  style={{
                    padding: '4px 12px', borderRadius: 16, cursor: 'pointer', fontSize: 12,
                    background: 'rgba(99,102,241,0.1)', color: 'var(--accent-text)',
                    border: '1px solid rgba(99,102,241,0.25)',
                  }}
                >
                  ⌕ {s}
                </button>
              ))}
            </div>
          )}

          {/* Quick searches */}
          {!searched && (
            <div style={{ display: 'flex', flexWrap: 'wrap', gap: 7, marginTop: 14 }} className="animate-fade">
              {QUICK_SEARCHES.map(q => (
                <button key={q} onClick={() => { setMode('text'); setQuery(q); runSearch(q, undefined, 'text'); }} style={{
                  padding: '5px 13px', borderRadius: 20, cursor: 'pointer', fontSize: 12,
                  background: 'var(--chip-bg)', color: 'var(--text2)',
                  border: '1px solid var(--border)', transition: 'all 0.15s', fontWeight: 500,
                }}
                onMouseEnter={e => { e.currentTarget.style.borderColor = 'rgba(99,102,241,0.4)'; e.currentTarget.style.color = '#818cf8'; }}
                onMouseLeave={e => { e.currentTarget.style.borderColor = 'var(--border)'; e.currentTarget.style.color = 'var(--text2)'; }}
                >{q}</button>
              ))}
            </div>
          )}
        </div>
      </div>

      {/* Content */}
      <div className="page-container-narrow">
        {/* Error / Helper Banner */}
        {error && (
          <div className="animate-fade" style={{
            display: 'flex', alignItems: 'center', gap: 10,
            background: voiceFallback && mode === 'voice' ? 'rgba(99,102,241,0.1)' : 'rgba(239,68,68,0.08)',
            border: voiceFallback && mode === 'voice' ? '1px solid rgba(99,102,241,0.28)' : '1px solid rgba(239,68,68,0.2)',
            borderRadius: 10, padding: '12px 16px', marginBottom: 20, fontSize: 13,
            color: voiceFallback && mode === 'voice' ? '#c7d2fe' : '#ef4444',
          }}>
            <span>{voiceFallback && mode === 'voice' ? 'ℹ' : '⚠'}</span> {error}
          </div>
        )}

        {/* Intent pill */}
        {intent && !loading && (
          <div className="animate-fade" style={{
            display: 'flex', alignItems: 'center', flexWrap: 'wrap', gap: 8,
            marginBottom: 20, padding: '10px 14px',
            background: 'rgba(99,102,241,0.06)', border: '1px solid rgba(99,102,241,0.15)', borderRadius: 10,
          }}>
            <span style={{ fontSize: 11, fontWeight: 700, color: 'var(--accent2)', letterSpacing: '0.5px', marginRight: 4 }}>INTENT</span>
            {mode === 'image' && detectedImageLabel && <span style={{ fontSize: 12, background: 'rgba(16,185,129,0.14)', color: '#10b981', padding: '2px 10px', borderRadius: 10, fontWeight: 600 }}>📷 Vision detected: &ldquo;{detectedImageLabel}&rdquo;</span>}
            {intent.corrected_query && <span style={{ fontSize: 12, background: 'rgba(6,182,212,0.12)', color: '#06b6d4', padding: '2px 10px', borderRadius: 10, fontWeight: 600 }}>Understood: &ldquo;{intent.corrected_query as string}&rdquo;</span>}
            {Array.isArray(intent.brands) && (intent.brands as string[]).map((b, i) => <span key={i} style={{ fontSize: 12, background: 'rgba(168,85,247,0.14)', color: '#c084fc', padding: '2px 10px', borderRadius: 10, fontWeight: 600 }}>{b}</span>)}
            {intent.category && <span style={{ fontSize: 12, background: 'rgba(99,102,241,0.15)', color: 'var(--accent2)', padding: '2px 10px', borderRadius: 10, fontWeight: 600 }}>{intent.category as string}</span>}
            {intent.budget && <span style={{ fontSize: 12, background: 'rgba(34,197,94,0.1)', color: '#22c55e', padding: '2px 10px', borderRadius: 10, fontWeight: 600 }}>₹{(intent.budget as number).toLocaleString('en-IN')}</span>}
            {(intent.specifications as Record<string,string>)?.ram && <span style={{ fontSize: 12, background: 'rgba(168,85,247,0.1)', color: '#a855f7', padding: '2px 10px', borderRadius: 10, fontWeight: 600 }}>{(intent.specifications as Record<string,string>).ram} RAM</span>}
            {(intent.priorities as string[])?.map((p, i) => <span key={i} style={{ fontSize: 12, background: 'rgba(245,158,11,0.1)', color: '#f59e0b', padding: '2px 10px', borderRadius: 10, fontWeight: 600 }}>{p}</span>)}
          </div>
        )}

        {/* Loading skeleton */}
        {loading && (
          <div style={{ display: 'flex', flexDirection: 'column', gap: 16 }}>
            <div style={{ textAlign: 'center', padding: '20px 0 12px', color: 'var(--text2)', fontSize: 13 }}>
              <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'center', gap: 10 }}>
                <span style={{ width: 16, height: 16, border: '2px solid rgba(99,102,241,0.3)', borderTopColor: '#818cf8', borderRadius: '50%', animation: 'spin 0.7s linear infinite', display: 'inline-block' }} />
                Running AI agents: Intent → Search → Review Analysis → Price Intelligence → Ranking…
              </div>
              {slowWait && (
                <p style={{ marginTop: 8, fontSize: 12, color: 'var(--text3)' }}>
                  Waking up cloud backend &amp; fetching live Indian store prices (first load can take 20–45s)…
                </p>
              )}
            </div>
            {[0,1,2].map(i => (
              <div key={i} style={{ background: 'var(--card-bg)', borderRadius: 16, overflow: 'hidden', border: '1px solid var(--border)' }}>
                <div className="skeleton" style={{ height: 3 }} />
                <div style={{ padding: '20px 22px' }}>
                  <div className="skeleton" style={{ height: 18, width: '55%', marginBottom: 10 }} />
                  <div className="skeleton" style={{ height: 13, width: '30%', marginBottom: 20 }} />
                  <div className="skeleton" style={{ height: 48, borderRadius: 10, marginBottom: 16 }} />
                  <div style={{ display: 'flex', gap: 24, justifyContent: 'space-around', marginBottom: 16 }}>
                    {[0,1,2,3].map(j => <div key={j} className="skeleton" style={{ width: 44, height: 60, borderRadius: 8 }} />)}
                  </div>
                  <div style={{ display: 'flex', gap: 8 }}>
                    <div className="skeleton" style={{ flex: 1, height: 38, borderRadius: 8 }} />
                    <div className="skeleton" style={{ flex: 1.5, height: 38, borderRadius: 8 }} />
                  </div>
                </div>
              </div>
            ))}
          </div>
        )}

        {/* Results */}
        {!loading && results.length > 0 && (
          <div>
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 18 }}>
              <div>
                <span style={{ fontSize: 16, fontWeight: 700, color: 'var(--text)' }}>{results.length} Results</span>
                <span style={{ fontSize: 12, color: 'var(--text3)', marginLeft: 10 }}>
                  {selectedIds.length > 0 && `${selectedIds.length} selected for comparison`}
                </span>
              </div>
              {selectedIds.length >= 2 && (
                <Link href={`/compare?ids=${selectedIds.join(',')}`} style={{
                  padding: '8px 20px', borderRadius: 9, background: 'rgba(99,102,241,0.9)', color: 'white',
                  textDecoration: 'none', fontSize: 13, fontWeight: 700,
                  boxShadow: '0 0 20px rgba(99,102,241,0.35)', transition: 'all 0.15s',
                }}>
                  Compare {selectedIds.length} →
                </Link>
              )}
            </div>
            <div style={{ display: 'flex', flexDirection: 'column', gap: 16 }}>
              {results.map((rec, i) => (
                <ProductCard key={rec.product.id} rec={rec} onSelect={toggleSelect}
                  selected={selectedIds.includes(rec.product.id)} idx={i} />
              ))}
            </div>
          </div>
        )}

        {/* Empty state */}
        {!loading && searched && results.length === 0 && !error && (
          <div className="animate-fade" style={{ textAlign: 'center', padding: '64px 0', color: 'var(--text3)' }}>
            <div style={{ fontSize: 48, marginBottom: 16, opacity: 0.4 }}>⌕</div>
            <p style={{ fontSize: 16, fontWeight: 600, marginBottom: 8, color: 'var(--text2)' }}>No products found</p>
            <p style={{ fontSize: 13, marginBottom: 20 }}>Try adjusting your search criteria</p>
            <div style={{ display: 'flex', flexDirection: 'column', gap: 6, fontSize: 13, maxWidth: 280, margin: '0 auto 16px' }}>
              {['Increase your budget', 'Broaden specifications', 'Try different keywords'].map(s => (
                <div key={s} style={{ padding: '8px 14px', background: 'var(--surface2)', borderRadius: 8, border: '1px solid var(--border)' }}>→ {s}</div>
              ))}
            </div>
            <button
              onClick={() => runSearch()}
              style={{
                padding: '9px 20px', borderRadius: 9, cursor: 'pointer', fontSize: 13, fontWeight: 600,
                background: 'rgba(99,102,241,0.16)', color: 'var(--accent2)',
                border: '1px solid rgba(99,102,241,0.35)',
              }}
            >
              ↻ Retry Search
            </button>
          </div>
        )}

        {/* Hero empty state */}
        {!searched && (
          <div className="animate-fade" style={{ textAlign: 'center', padding: '64px 0' }}>
            <div style={{ display: 'flex', justifyContent: 'center', marginBottom: 22 }}>
              <BrandLogo size={68} />
            </div>
            <p style={{ fontSize: 17, fontWeight: 700, color: 'var(--text)', marginBottom: 8, letterSpacing: '-0.3px' }}>
              What are you looking for?
            </p>
            <p style={{ fontSize: 13, color: 'var(--text3)', maxWidth: 360, margin: '0 auto' }}>
              Describe what you need in natural language — budget, specs, use case. Our AI agents find and rank the best options.
            </p>
          </div>
        )}
      </div>
    </div>
  );
}
