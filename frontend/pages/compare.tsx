import { useState, useEffect } from 'react';
import { useRouter } from 'next/router';
import Link from 'next/link';
import { compareProducts, listProducts } from '../services/api';

type Product = {
  id: string; product_name: string; brand: string; category: string;
  price: number; currency: string; original_price: number; discount: number;
  rating: number; review_count: number; availability: string;
  specifications: Record<string, string>;
  review_trust_score: number; value_score: number; trend_score: number;
  sustainability: Record<string, boolean>; source: string;
};

const COMPARE_KEYS = [
  { key: 'price', label: 'Price', fmt: (v?: number | null) => (v != null ? `₹${Number(v).toLocaleString('en-IN')}` : '—') },
  { key: 'rating', label: 'Rating', fmt: (v?: number | null) => (v != null ? `${v}/5 ⭐` : '—') },
  { key: 'review_count', label: 'Reviews', fmt: (v?: number | null) => (v != null ? Number(v).toLocaleString() : '—') },
  { key: 'review_trust_score', label: 'Review Trust', fmt: (v?: number | null) => (v != null ? `${Number(v).toFixed(0)}/100` : '—') },
  { key: 'value_score', label: 'Value Score', fmt: (v?: number | null) => (v != null ? `${Number(v).toFixed(0)}/100` : '—') },
  { key: 'trend_score', label: 'Trend Score', fmt: (v?: number | null) => (v != null ? `${Number(v).toFixed(0)}/100` : '—') },
  { key: 'availability', label: 'Availability', fmt: (v?: string | null) => v || '—' },
];

type RowResult = { status: 'none' | 'all_tied' | 'winner'; winners: number[] };

function analyzeRowWinners(products: Product[], key: string): RowResult {
  if (key === 'availability') return { status: 'none', winners: [] };
  const rawVals = products.map(p => (p as Record<string, unknown>)[key]);
  const numPairs = rawVals
    .map((v, idx) => ({ idx, val: typeof v === 'number' ? v : null }))
    .filter((x): x is { idx: number; val: number } => x.val !== null);
  if (numPairs.length < 2) return { status: 'none', winners: [] };
  const target = key === 'price'
    ? Math.min(...numPairs.map(x => x.val))
    : Math.max(...numPairs.map(x => x.val));
  const winners = numPairs.filter(x => x.val === target).map(x => x.idx);
  if (winners.length === numPairs.length) {
    return { status: 'all_tied', winners };
  }
  return { status: 'winner', winners };
}

function extractProductHighlights(p: Product): string[] {
  const txt = `${p.product_name} ${JSON.stringify(p.specifications || {})}`.toLowerCase();
  const tags: string[] = [];
  if (txt.includes('anc') || txt.includes('noise cancell')) tags.push('ANC');
  const ipx = txt.match(/ipx\d|ip\d{2}/i);
  if (ipx) tags.push(ipx[0].toUpperCase() + ' Water Resistant');
  const play = txt.match(/(\d+\s*(?:hr|hrs|hour|hours)\s*(?:playtime|battery)?)/i);
  if (play) tags.push(play[1]);
  if (txt.includes('wireless charging')) tags.push('Wireless Charging');
  if (txt.includes('bluetooth') || txt.includes('tws')) tags.push('Bluetooth / TWS');
  if (txt.includes('5g')) tags.push('5G');
  if (txt.includes('ssd')) tags.push('SSD');
  return Array.from(new Set(tags));
}

function computeComparisonVerdict(products: Product[]) {
  if (products.length < 2) return null;
  const minPrice = Math.min(...products.map(p => p.price || Infinity));
  const maxPrice = Math.max(...products.map(p => p.price || 0));

  const scored = products.map((p, idx) => {
    const baseScore =
      (p.rating || 0) * 10 +
      (p.review_trust_score || 0) * 0.25 +
      (p.value_score || 0) * 0.35 +
      (p.trend_score || 0) * 0.15 +
      Math.min(10, (p.review_count || 0) / 10);
    const priceBonus = maxPrice > minPrice && p.price
      ? ((maxPrice - p.price) / (maxPrice - minPrice)) * 18
      : 0;
    const featCount = Object.keys(p.specifications || {}).length + extractProductHighlights(p).length;
    return { p, idx, total: baseScore + priceBonus, featCount, priceBonus };
  });

  scored.sort((a, b) => b.total - a.total || (a.p.price || 0) - (b.p.price || 0));
  const best = scored[0];
  const second = scored[1];
  const priceDiff = (second.p.price || 0) - (best.p.price || 0);
  const pctCheaper = second.p.price > 0 && priceDiff > 0 ? Math.round((priceDiff / second.p.price) * 100) : 0;

  const ties = COMPARE_KEYS
    .filter(k => analyzeRowWinners(products, k.key).status === 'all_tied')
    .map(k => k.label);

  const reasons: string[] = [];
  if (priceDiff > 0) {
    reasons.push(`₹${priceDiff.toLocaleString('en-IN')} cheaper (${pctCheaper}% lower price)`);
  }
  const bestHighlights = extractProductHighlights(best.p);
  if (bestHighlights.length > 0) {
    reasons.push(`Features: ${bestHighlights.slice(0, 3).join(', ')}`);
  }
  const altOnlyFeatures = extractProductHighlights(second.p).filter(f => !bestHighlights.includes(f));

  return {
    winner: best.p,
    runnerUp: second.p,
    reasons,
    ties,
    altNote: altOnlyFeatures.length > 0
      ? `${second.p.brand || 'Option 2'} stands out if you specifically want: ${altOnlyFeatures.join(', ')}.`
      : null,
  };
}

export default function ComparePage() {
  const router = useRouter();
  const [allProducts, setAllProducts] = useState<Product[]>([]);
  const [selected, setSelected] = useState<string[]>([]);
  const [compared, setCompared] = useState<Product[]>([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');
  const [hint, setHint] = useState('');

  useEffect(() => {
    listProducts().then(setAllProducts).catch(() => {});
  }, []);

  useEffect(() => {
    if (!router.isReady) return;
    const ids = router.query.ids as string;
    if (ids) {
      const parsed = Array.from(new Set(ids.split(',').filter(Boolean)));
      setSelected(parsed);
      if (parsed.length >= 2) {
        setHint('');
        runCompare(parsed);
      } else if (parsed.length === 1) {
        setError('');
        setHint('1 product pre-selected — pick at least 1 more product below to compare side-by-side.');
      }
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [router.isReady, router.query.ids]);

  const toggleSelect = (id: string) => {
    setSelected(prev =>
      prev.includes(id) ? prev.filter(x => x !== id) : prev.length < 5 ? [...prev, id] : prev
    );
  };

  const runCompare = async (ids: string[] = selected) => {
    if (ids.length < 2) { setError('Select at least 2 products to compare.'); return; }
    setLoading(true); setError('');
    try {
      const data = await compareProducts(ids);
      setCompared(data);
    } catch {
      setError('Comparison failed. Please try again.');
    } finally {
      setLoading(false);
    }
  };

  return (
    <main className="page-container">
      <h1 style={{ fontSize: 'clamp(22px, 5vw, 28px)', fontWeight: 800, marginBottom: 8 }}>Product Comparison</h1>
      <p style={{ color: 'var(--text2)', fontSize: 14, marginBottom: 28 }}>
        Select 2 to 5 products for a side-by-side analysis.
      </p>

      {/* Product picker */}
      <div style={{
        background: 'var(--card-bg)', border: '1px solid var(--border)',
        borderRadius: 14, padding: 20, marginBottom: 24,
      }}>
        <h2 style={{ fontSize: 12, fontWeight: 700, color: 'var(--text2)', textTransform: 'uppercase', letterSpacing: 1, margin: '0 0 14px' }}>
          Select Products
        </h2>
        <div style={{ display: 'flex', flexWrap: 'wrap', gap: 8, marginBottom: 14 }}>
          {allProducts.map(p => {
            const isSel = selected.includes(p.id);
            return (
              <button
                key={p.id}
                onClick={() => toggleSelect(p.id)}
                style={{
                  padding: '7px 14px', borderRadius: 8, fontSize: 13, fontWeight: 500,
                  border: '1px solid', cursor: 'pointer', textAlign: 'left', maxWidth: '100%',
                  borderColor: isSel ? '#818cf8' : 'var(--border2)',
                  background: isSel ? 'var(--accent-soft)' : 'var(--chip-bg)',
                  color: isSel ? 'var(--accent-text)' : 'var(--text)',
                }}
              >
                {isSel ? '✓ ' : ''}{p.product_name}
              </button>
            );
          })}
        </div>
        <button
          onClick={() => runCompare()}
          disabled={selected.length < 2 || loading}
          className="btn btn-primary"
        >
          {loading ? 'Comparing…' : `Compare ${selected.length} Products`}
        </button>
        {hint && selected.length < 2 && <p style={{ color: 'var(--accent2)', fontSize: 13, marginTop: 8 }}>{hint}</p>}
        {error && <p style={{ color: '#f87171', fontSize: 13, marginTop: 8 }}>{error}</p>}
      </div>

      {/* Comparison verdict & table */}
      {compared.length >= 2 && (() => {
        const verdict = computeComparisonVerdict(compared);
        return (
          <div style={{ overflowX: 'auto' }}>
            {verdict && (
              <div style={{
                background: 'var(--green-bg)',
                border: '1px solid rgba(34,197,94,0.3)',
                borderRadius: 14,
                padding: '16px 20px',
                marginBottom: 18,
              }}>
                <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: 10, marginBottom: 6 }}>
                  <span style={{ fontSize: 11, fontWeight: 800, color: 'var(--green)', letterSpacing: '0.6px', textTransform: 'uppercase' }}>
                    ✦ AI Winner &amp; Tie-Breaker Recommendation
                  </span>
                  {verdict.ties.length > 0 && (
                    <span style={{ fontSize: 11, color: 'var(--accent2)', fontWeight: 600 }}>
                      Tied on: {verdict.ties.join(', ')}
                    </span>
                  )}
                </div>
                <div style={{ fontSize: 16, fontWeight: 800, color: 'var(--text)', marginBottom: 6 }}>
                  Best Choice: {verdict.winner.product_name} (₹{verdict.winner.price?.toLocaleString('en-IN')})
                </div>
                <div style={{ fontSize: 13, color: 'var(--text)', lineHeight: 1.5 }}>
                  <strong>Why choose this:</strong> {verdict.reasons.join(' · ') || 'Best overall score balance'}.
                </div>
                {verdict.altNote && (
                  <div style={{ fontSize: 12, color: 'var(--text2)', marginTop: 4 }}>
                    <strong>Alternative note:</strong> {verdict.altNote}
                  </div>
                )}
              </div>
            )}

            <div style={{ overflowX: 'auto', WebkitOverflowScrolling: 'touch', borderRadius: 14, border: '1px solid var(--border)' }}>
              <table style={{
                width: '100%', borderCollapse: 'collapse',
                background: 'var(--card-bg)',
              }}>
                <thead>
                  <tr style={{ background: 'var(--chip-bg)' }}>
                    <th style={{ padding: '12px 14px', textAlign: 'left', fontSize: 12, color: 'var(--text2)', fontWeight: 700, minWidth: 115, borderBottom: '1px solid var(--border)', position: 'sticky', left: 0, background: 'var(--surface)', zIndex: 2 }}>
                      Attribute
                    </th>
                    {compared.map(p => (
                      <th key={p.id} style={{ padding: '12px 14px', textAlign: 'center', fontSize: 13, fontWeight: 700, borderBottom: '1px solid var(--border)', minWidth: 150, color: 'var(--text)' }}>
                        <Link href={`/product/${p.id}`} style={{ color: 'var(--accent-text)' }}>{p.product_name}</Link>
                        <div style={{ fontWeight: 400, color: 'var(--text2)', fontSize: 12 }}>{p.brand} · {p.source || 'Live Store'}</div>
                      </th>
                    ))}
                  </tr>
                </thead>
                <tbody>
                  {COMPARE_KEYS.map((row, ri) => {
                    const res = analyzeRowWinners(compared, row.key);
                    return (
                      <tr key={row.key} style={{ background: ri % 2 === 0 ? 'transparent' : 'var(--surface2)' }}>
                        <td style={{ padding: '12px 14px', fontSize: 13, color: 'var(--text2)', fontWeight: 600, borderBottom: '1px solid var(--border)', position: 'sticky', left: 0, background: ri % 2 === 0 ? 'var(--surface)' : 'var(--surface2)', zIndex: 1 }}>
                          {row.label}
                        </td>
                      {compared.map((p, ci) => {
                        const val = (p as Record<string, unknown>)[row.key];
                        const isBest = res.status === 'winner' && res.winners.includes(ci) && val != null;
                        const isTied = res.status === 'all_tied' && val != null;
                        return (
                          <td key={p.id} style={{
                            padding: '12px 16px', textAlign: 'center', fontSize: 14, fontWeight: isBest ? 700 : 500,
                            color: isBest ? 'var(--green)' : isTied ? 'var(--accent2)' : 'var(--text)',
                            background: isBest ? 'var(--green-bg)' : isTied ? 'var(--accent-soft)' : 'transparent',
                            borderBottom: '1px solid var(--border)',
                          }}>
                            {val != null ? row.fmt(val as number & string) : '—'}
                            {isBest && <span style={{ fontSize: 10, marginLeft: 5, fontWeight: 800 }}>★ Best</span>}
                            {isTied && <span style={{ fontSize: 10, marginLeft: 5, fontWeight: 700 }}>= Tie</span>}
                          </td>
                        );
                      })}
                    </tr>
                  );
                })}

                {/* Specifications & Features comparison */}
                <tr style={{ background: 'var(--chip-bg)' }}>
                  <td colSpan={compared.length + 1} style={{ padding: '10px 16px', fontSize: 11, fontWeight: 700, color: 'var(--text2)', textTransform: 'uppercase', letterSpacing: 1 }}>
                    Specifications &amp; Key Features
                  </td>
                </tr>
                {(() => {
                  const allSpecKeys = Array.from(new Set(compared.flatMap(p => Object.keys(p.specifications || {}))));
                  return (
                    <>
                      {allSpecKeys.map(sk => (
                        <tr key={sk}>
                          <td style={{ padding: '10px 16px', fontSize: 13, color: 'var(--text2)', borderBottom: '1px solid var(--border)', textTransform: 'capitalize' }}>
                            {sk}
                          </td>
                          {compared.map(p => (
                            <td key={p.id} style={{ padding: '10px 16px', textAlign: 'center', fontSize: 13, color: 'var(--text)', borderBottom: '1px solid var(--border)' }}>
                              {p.specifications?.[sk] || '—'}
                            </td>
                          ))}
                        </tr>
                      ))}
                      <tr>
                        <td style={{ padding: '10px 16px', fontSize: 13, color: 'var(--text2)', borderBottom: '1px solid var(--border)' }}>
                          Key Features
                        </td>
                        {compared.map(p => {
                          const feats = extractProductHighlights(p);
                          return (
                            <td key={p.id} style={{ padding: '10px 16px', textAlign: 'center', fontSize: 12.5, color: 'var(--text)', borderBottom: '1px solid var(--border)' }}>
                              {feats.length > 0 ? feats.join(' · ') : '—'}
                            </td>
                          );
                        })}
                      </tr>
                    </>
                  );
                })()}

                {/* Sustainability row */}
                <tr>
                  <td style={{ padding: '12px 16px', fontSize: 13, color: 'var(--text2)', fontWeight: 600, borderBottom: '1px solid var(--border)' }}>
                    Sustainability Tags
                  </td>
                  {compared.map(p => (
                    <td key={p.id} style={{ padding: '12px 16px', textAlign: 'center', fontSize: 12, color: 'var(--green)', borderBottom: '1px solid var(--border)' }}>
                      {Object.keys(p.sustainability || {}).filter(k => (p.sustainability as Record<string, boolean>)[k]).join(', ') || 'Standard category profile'}
                    </td>
                  ))}
                </tr>

                {/* Store prices shortcut */}
                <tr>
                  <td style={{ padding: '12px 16px', fontSize: 13, color: 'var(--text2)', fontWeight: 600 }}>
                    Multi-Store Prices
                  </td>
                  {compared.map(p => (
                    <td key={p.id} style={{ padding: '12px 16px', textAlign: 'center' }}>
                      <Link href={`/product/${p.id}`} style={{ color: 'var(--accent2)', fontSize: 12, fontWeight: 600 }}>
                        Check All Sites →
                      </Link>
                    </td>
                  ))}
                </tr>
              </tbody>
            </table>
            </div>

            <p style={{ fontSize: 11, color: 'var(--text2)', marginTop: 10, fontStyle: 'italic' }}>
              ★ Best = Strict winner in row · = Tie = Equal score across compared products
            </p>
          </div>
        );
      })()}

      {compared.length === 0 && !loading && (
        <div style={{ textAlign: 'center', padding: '60px 0', color: 'var(--text2)' }}>
          <div style={{ fontSize: 40, marginBottom: 12 }}>📊</div>
          <p>Select 2–5 products above to start comparing.</p>
          <Link href="/search" style={{ color: 'var(--accent2)', fontSize: 14 }}>Or search for products first →</Link>
        </div>
      )}
    </main>
  );
}
