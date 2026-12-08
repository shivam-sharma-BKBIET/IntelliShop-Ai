import { useState, useEffect } from 'react';
import Link from 'next/link';
import {
  LineChart, Line, XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer,
} from 'recharts';
import {
  getTrending, getPriceIntelligence, getReviewAnalysis, getSustainability, getStorePrices,
} from '../services/api';

type TrendProduct = {
  product_id: string; product_name: string; brand: string;
  price: number; currency: string; trend_score: number; rating: number; category: string;
};

type PriceData = {
  current_price: number; average_price: number; lowest_observed_price: number;
  highest_observed_price: number; price_trend: string; discount_percentage: number;
  buy_recommendation?: string; buy_confidence?: number; buy_reason?: string;
  history: { date: string; price: number }[];
};

type ReviewData = {
  trust_score: number; sentiment_positive: number; sentiment_negative: number;
  common_pros: string[]; common_cons: string[]; analysis_summary: string;
  suspicious_review_count: number;
};

type SustainData = {
  overall_score: number; energy_efficiency_score: number; repairability_score: number;
  recyclability_score: number; materials_score?: number; evidence: string[];
};

type StoreData = {
  lowest_price: number; best_store: string; max_savings: number;
  stores: { store_name: string; effective_price: number; badge?: string | null }[];
};

const cardStyle: React.CSSProperties = {
  background: 'var(--card-bg)',
  border: '1px solid var(--border)',
  borderRadius: 14,
  padding: 20,
};

function ScoreRing({ value, label, color }: { value: number; label: string; color: string }) {
  const r = 28; const circ = 2 * Math.PI * r;
  const dash = (Math.max(0, Math.min(100, value || 0)) / 100) * circ;
  return (
    <div style={{ textAlign: 'center' }}>
      <svg width={72} height={72} style={{ transform: 'rotate(-90deg)' }}>
        <circle cx={36} cy={36} r={r} fill="none" stroke="var(--border)" strokeWidth={6} />
        <circle cx={36} cy={36} r={r} fill="none" stroke={color} strokeWidth={6}
          strokeDasharray={`${dash} ${circ}`} strokeLinecap="round" style={{ transition: 'stroke-dasharray 0.5s ease' }}
        />
        <text x="50%" y="50%" textAnchor="middle" dominantBaseline="middle"
          style={{ transform: 'rotate(90deg)', transformOrigin: '36px 36px', fill: 'var(--text)', fontSize: 14, fontWeight: 700 }}>
          {value?.toFixed(0)}
        </text>
      </svg>
      <div style={{ fontSize: 11, color: 'var(--text2)', marginTop: 4 }}>{label}</div>
    </div>
  );
}

export default function Dashboard() {
  const [trending, setTrending] = useState<TrendProduct[]>([]);
  const [selected, setSelected] = useState<TrendProduct | null>(null);
  const [priceData, setPriceData] = useState<PriceData | null>(null);
  const [reviewData, setReviewData] = useState<ReviewData | null>(null);
  const [sustainData, setSustainData] = useState<SustainData | null>(null);
  const [storeData, setStoreData] = useState<StoreData | null>(null);
  const [loading, setLoading] = useState(true);
  const [detailLoading, setDetailLoading] = useState(false);
  const [error, setError] = useState('');

  useEffect(() => {
    getTrending().then(d => {
      setTrending(d);
      setLoading(false);
      if (d.length > 0) loadProduct(d[0]);
    }).catch(() => {
      setError('Could not load trending products right now.');
      setLoading(false);
    });
  }, []);

  const loadProduct = async (p: TrendProduct) => {
    setSelected(p);
    setDetailLoading(true);
    try {
      const [priceRes, reviewRes, sustainRes, storesRes] = await Promise.allSettled([
        getPriceIntelligence(p.product_id),
        getReviewAnalysis(p.product_id),
        getSustainability(p.product_id),
        getStorePrices(p.product_id),
      ]);
      setPriceData(priceRes.status === 'fulfilled' ? priceRes.value : null);
      setReviewData(reviewRes.status === 'fulfilled' ? reviewRes.value : null);
      setSustainData(sustainRes.status === 'fulfilled' ? sustainRes.value : null);
      setStoreData(storesRes.status === 'fulfilled' ? storesRes.value : null);
    } finally { setDetailLoading(false); }
  };

  const priceTrendColor = priceData?.price_trend === 'falling' ? '#4ade80'
    : priceData?.price_trend === 'rising' ? '#f87171' : '#a0a0b8';

  return (
    <main className="page-container">
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 24, flexWrap: 'wrap', gap: 12 }}>
        <div>
          <h1 style={{ fontSize: 'clamp(22px, 5vw, 28px)', fontWeight: 800, margin: '0 0 4px', color: 'var(--text)' }}>Shopping Pulse Dashboard</h1>
          <p style={{ color: 'var(--text2)', fontSize: 14, margin: 0 }}>
            Real-time product intelligence — cross-store deals, 30-day prices, reviews &amp; sustainability
          </p>
        </div>
      </div>

      {loading && <p style={{ color: 'var(--text2)' }}>Loading trending products…</p>}
      {error && (
        <div style={{ background: 'rgba(239,68,68,0.1)', border: '1px solid rgba(239,68,68,0.25)', borderRadius: 10, padding: '10px 14px', marginBottom: 16, fontSize: 13, color: '#f87171' }}>
          {error}
        </div>
      )}

      <div className="split-sidebar-grid">
        {/* Sidebar — trending */}
        <div>
          <h2 style={{ fontSize: 12, fontWeight: 700, color: 'var(--text2)', textTransform: 'uppercase', letterSpacing: 1, marginBottom: 12 }}>
            Trending Products
          </h2>
          <div style={{ display: 'flex', flexDirection: 'column', gap: 8 }}>
            {trending.map(p => {
              const isSel = selected?.product_id === p.product_id;
              return (
                <button
                  key={p.product_id}
                  onClick={() => loadProduct(p)}
                  style={{
                    background: isSel ? 'rgba(99,102,241,0.16)' : 'var(--card-bg)',
                    border: `1px solid ${isSel ? 'rgba(99,102,241,0.6)' : 'var(--border)'}`,
                    borderRadius: 10, padding: '12px 14px', cursor: 'pointer', textAlign: 'left',
                    color: 'var(--text)', transition: 'all 0.12s',
                  }}
                >
                  <div style={{ fontWeight: 700, fontSize: 13, marginBottom: 3, color: 'var(--text)' }}>{p.product_name}</div>
                  <div style={{ fontSize: 12, color: 'var(--text2)' }}>
                    {p.brand} · ₹{p.price?.toLocaleString('en-IN')} ·{' '}
                    {p.trend_score >= 80 ? '🔥' : p.trend_score >= 60 ? '📈' : '→'} {p.trend_score?.toFixed(0)}
                  </div>
                </button>
              );
            })}
          </div>
          <div style={{ marginTop: 16 }}>
            <Link href="/search" className="btn btn-primary" style={{ width: '100%', justifyContent: 'center' }}>
              + New AI Search
            </Link>
          </div>
        </div>

        {/* Main detail panel */}
        {selected ? (
          <div>
            <div style={{ ...cardStyle, marginBottom: 20 }}>
              <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start', flexWrap: 'wrap', gap: 12 }}>
                <div>
                  <h2 style={{ margin: '0 0 4px', fontSize: 22, fontWeight: 800, color: 'var(--text)' }}>{selected.product_name}</h2>
                  <p style={{ margin: 0, color: 'var(--text2)', fontSize: 14 }}>
                    {selected.brand} · ⭐ {selected.rating}/5
                  </p>
                  {storeData && (
                    <div style={{ marginTop: 8, fontSize: 12, color: '#4ade80', fontWeight: 600 }}>
                      Best store deal: ₹{storeData.lowest_price.toLocaleString('en-IN')} on {storeData.best_store}
                      {storeData.max_savings > 0 ? ` (Save up to ₹${storeData.max_savings.toLocaleString('en-IN')})` : ''}
                    </div>
                  )}
                </div>
                <div style={{ textAlign: 'right' }}>
                  <div style={{ fontSize: 28, fontWeight: 800, color: 'var(--text)' }}>₹{selected.price?.toLocaleString('en-IN')}</div>
                  <div style={{ fontSize: 13, color: priceTrendColor, fontWeight: 600 }}>
                    {priceData?.price_trend === 'falling' ? '↓ Price falling' : priceData?.price_trend === 'rising' ? '↑ Price rising' : '→ Stable'}
                  </div>
                  <Link href={`/product/${selected.product_id}`} style={{ display: 'inline-block', marginTop: 8, fontSize: 12, color: 'var(--accent2)', fontWeight: 600 }}>
                    Compare All {storeData?.stores?.length || 6} Store Prices →
                  </Link>
                </div>
              </div>
            </div>

            {detailLoading && <p style={{ color: 'var(--text2)' }}>Loading intelligence…</p>}

            {!detailLoading && (
              <div className="two-col-grid">
                {/* Price chart */}
                {priceData && (
                  <div style={{ ...cardStyle, gridColumn: '1 / -1' }}>
                    <h3 style={{ margin: '0 0 16px', fontSize: 12, fontWeight: 700, color: 'var(--text2)', textTransform: 'uppercase', letterSpacing: 1 }}>
                      Price Intelligence — 30 Day History
                    </h3>
                    <div style={{ display: 'flex', gap: 28, marginBottom: 16, flexWrap: 'wrap' }}>
                      {[
                        { label: 'Current', value: `₹${priceData.current_price?.toLocaleString('en-IN')}`, color: 'var(--text)' },
                        { label: '30d Average', value: `₹${priceData.average_price?.toLocaleString('en-IN')}`, color: '#a0a0b8' },
                      { label: 'Lowest Observed', value: `₹${priceData.lowest_observed_price?.toLocaleString('en-IN')}`, color: 'var(--green)' },
                      { label: 'Discount', value: priceData.discount_percentage ? `${priceData.discount_percentage}%` : '—', color: 'var(--amber)' },
                      ...(priceData.buy_recommendation ? [{
                        label: 'Buy Prediction',
                        value: `${priceData.buy_recommendation.replace('_', ' ')} (${Math.round((priceData.buy_confidence || 0.7) * 100)}%)`,
                        color: priceData.buy_recommendation === 'BUY_NOW' ? 'var(--green)' : 'var(--accent2)',
                      }] : []),
                      ].map(s => (
                        <div key={s.label}>
                          <div style={{ fontSize: 11, color: 'var(--text2)', marginBottom: 2 }}>{s.label}</div>
                          <div style={{ fontSize: 18, fontWeight: 700, color: s.color }}>{s.value}</div>
                        </div>
                      ))}
                    </div>
                    <ResponsiveContainer width="100%" height={190}>
                      <LineChart data={priceData.history.slice(-30)}>
                        <CartesianGrid strokeDasharray="3 3" stroke="var(--border)" />
                        <XAxis dataKey="date" tick={{ fontSize: 10, fill: '#a0a0b8' }} tickFormatter={v => v?.slice(5)} interval={4} />
                        <YAxis tick={{ fontSize: 11, fill: '#a0a0b8' }} tickFormatter={v => `₹${(v / 1000).toFixed(0)}k`} />
                        <Tooltip
                          contentStyle={{ background: 'var(--surface)', border: '1px solid var(--border2)', borderRadius: 8, color: 'var(--text)' }}
                          formatter={(v: number) => `₹${v?.toLocaleString('en-IN')}`}
                          labelFormatter={l => `Date: ${l}`}
                        />
                        <Line type="monotone" dataKey="price" stroke="#6366f1" strokeWidth={2.5} dot={{ r: 4 }} activeDot={{ r: 6 }} />
                      </LineChart>
                    </ResponsiveContainer>
                  </div>
                )}

                {/* Review intelligence */}
                {reviewData && (
                  <div style={cardStyle}>
                    <h3 style={{ margin: '0 0 16px', fontSize: 12, fontWeight: 700, color: 'var(--text2)', textTransform: 'uppercase', letterSpacing: 1 }}>
                      Review Intelligence
                    </h3>
                    <div style={{ display: 'flex', gap: 16, marginBottom: 16, justifyContent: 'space-around' }}>
                      <ScoreRing value={reviewData.trust_score} label="Trust Score" color="#818cf8" />
                      <ScoreRing value={reviewData.sentiment_positive * 100} label="Positive %" color="#4ade80" />
                      <ScoreRing value={reviewData.sentiment_negative * 100} label="Negative %" color="#f87171" />
                    </div>
                    {reviewData.common_pros.length > 0 && (
                      <div style={{ marginBottom: 10 }}>
                        <p style={{ fontSize: 12, fontWeight: 700, margin: '0 0 6px', color: 'var(--text)' }}>Most praised:</p>
                        <div style={{ display: 'flex', gap: 6, flexWrap: 'wrap' }}>
                          {reviewData.common_pros.map(p => (
                            <span key={p} className="badge badge-green">{p}</span>
                          ))}
                        </div>
                      </div>
                    )}
                    {reviewData.suspicious_review_count > 0 && (
                      <div style={{ background: 'rgba(245,158,11,0.1)', border: '1px solid rgba(245,158,11,0.25)', borderRadius: 8, padding: '8px 10px', fontSize: 12, color: '#fbbf24', marginTop: 8 }}>
                        ⚠ {reviewData.suspicious_review_count} potentially suspicious review(s) flagged
                      </div>
                    )}
                    <p style={{ fontSize: 12, color: 'var(--text2)', margin: '10px 0 0', lineHeight: 1.5 }}>{reviewData.analysis_summary}</p>
                  </div>
                )}

                {/* Sustainability */}
                {sustainData && (
                  <div style={cardStyle}>
                    <h3 style={{ margin: '0 0 16px', fontSize: 12, fontWeight: 700, color: 'var(--text2)', textTransform: 'uppercase', letterSpacing: 1 }}>
                      Sustainability Score
                    </h3>
                    <ScoreRing value={sustainData.overall_score} label="Overall" color="#4ade80" />
                    <div style={{ marginTop: 16 }}>
                      {[
                        { label: 'Energy Efficiency', value: sustainData.energy_efficiency_score, color: 'var(--accent2)' },
                        { label: 'Recyclability', value: sustainData.recyclability_score, color: '#4ade80' },
                        { label: 'Materials', value: sustainData.materials_score ?? sustainData.energy_efficiency_score, color: '#a855f7' },
                      ].map(s => (
                        <div key={s.label} style={{ marginBottom: 10 }}>
                          <div style={{ display: 'flex', justifyContent: 'space-between', fontSize: 12, marginBottom: 3 }}>
                            <span style={{ color: 'var(--text2)' }}>{s.label}</span>
                            <span style={{ fontWeight: 700, color: s.color }}>{s.value?.toFixed(0)}</span>
                          </div>
                          <div style={{ height: 5, background: 'var(--chip-bg)', borderRadius: 3 }}>
                            <div style={{ height: '100%', width: `${Math.min(100, Math.max(0, s.value || 0))}%`, background: s.color, borderRadius: 3 }} />
                          </div>
                        </div>
                      ))}
                    </div>
                    <div style={{ marginTop: 12 }}>
                      {sustainData.evidence.map(e => (
                        <div key={e} style={{ fontSize: 12, color: 'var(--text)', marginBottom: 3 }}>{e}</div>
                      ))}
                    </div>
                  </div>
                )}
              </div>
            )}
          </div>
        ) : (
          <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'center', color: 'var(--text2)', fontSize: 14 }}>
            Select a product from the sidebar to view intelligence.
          </div>
        )}
      </div>
    </main>
  );
}
