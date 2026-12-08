import { useState, useEffect } from 'react';
import { useRouter } from 'next/router';
import Link from 'next/link';
import {
  getProduct, getPriceIntelligence, getReviewAnalysis,
  getSustainability, getTrend, getStorePrices,
} from '../../services/api';
import { LineChart, Line, XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer } from 'recharts';

type Product = {
  id: string; product_name: string; brand: string; category: string;
  price: number; currency: string; original_price: number; discount: number;
  rating: number; review_count: number; availability: string;
  specifications: Record<string, string>;
  seller: Record<string, string | number>; shipping: Record<string, string | boolean>;
  return_policy: Record<string, string | number>;
  review_trust_score: number; value_score: number; trend_score: number; data_confidence: number;
  source: string; source_url: string; sustainability: Record<string, boolean>;
};

type StoreListing = {
  store_name: string;
  store_url: string;
  matched_title?: string | null;
  listed_price: number;
  shipping_fee: number;
  instant_discount: number;
  effective_price: number;
  currency: string;
  in_stock: boolean;
  seller_rating: number;
  delivery_estimate: string;
  badge?: string | null;
  is_live?: boolean;
  price_diff_from_lowest: number;
};

type ExternalStoreLink = {
  store_name: string;
  url: string;
  note: string;
};

type CrossStoreData = {
  product_id: string;
  product_name: string;
  lowest_price: number;
  highest_price: number;
  max_savings: number;
  best_store: string;
  currency: string;
  stores: StoreListing[];
  external_links?: ExternalStoreLink[];
};

const cardStyle: React.CSSProperties = {
  background: 'var(--card-bg)',
  border: '1px solid var(--border)',
  borderRadius: 14,
  padding: 24,
};

export default function ProductDetail() {
  const router = useRouter();
  const { id } = router.query as { id: string };
  const [product, setProduct] = useState<Product | null>(null);
  const [storeData, setStoreData] = useState<CrossStoreData | null>(null);
  const [priceData, setPriceData] = useState<Record<string, unknown> | null>(null);
  const [reviewData, setReviewData] = useState<Record<string, unknown> | null>(null);
  const [sustainData, setSustainData] = useState<Record<string, unknown> | null>(null);
  const [trendData, setTrendData] = useState<Record<string, unknown> | null>(null);
  const [loading, setLoading] = useState(true);
  const [tab, setTab] = useState<'stores' | 'overview' | 'price' | 'reviews' | 'sustainability'>('stores');

  useEffect(() => {
    if (!id) return;
    let active = true;
    setLoading(true);
    getProduct(id)
      .then((p) => {
        if (!active) return;
        setProduct(p);
        setLoading(false);
        Promise.allSettled([
          getPriceIntelligence(id), getReviewAnalysis(id),
          getSustainability(id), getTrend(id), getStorePrices(id),
        ]).then(([priceRes, reviewRes, sustainRes, trendRes, storesRes]) => {
          if (!active) return;
          setPriceData(priceRes.status === 'fulfilled' ? priceRes.value : null);
          setReviewData(reviewRes.status === 'fulfilled' ? reviewRes.value : null);
          setSustainData(sustainRes.status === 'fulfilled' ? sustainRes.value : null);
          setTrendData(trendRes.status === 'fulfilled' ? trendRes.value : null);
          setStoreData(storesRes.status === 'fulfilled' ? storesRes.value : null);
        });
      })
      .catch(() => {
        if (!active) return;
        setProduct(null);
        setLoading(false);
      });
    return () => { active = false; };
  }, [id]);

  if (loading) {
    return (
      <main style={{ padding: 48, textAlign: 'center', color: 'var(--text2)' }}>
        Loading product intelligence &amp; multi-store prices…
      </main>
    );
  }
  if (!product) {
    return (
      <main style={{ padding: 48, textAlign: 'center', color: 'var(--text)' }}>
        <p style={{ marginBottom: 12 }}>Product not found.</p>
        <Link href="/search" style={{ color: 'var(--accent2)' }}>← Back to Search</Link>
      </main>
    );
  }

  const tabs = [
    { key: 'stores' as const, label: 'All Store Prices' },
    { key: 'overview' as const, label: 'Overview & Specs' },
    { key: 'price' as const, label: '30-Day Price History' },
    { key: 'reviews' as const, label: 'Reviews' },
    { key: 'sustainability' as const, label: 'Sustainability' },
  ];

  return (
    <main className="page-container" style={{ maxWidth: 1040 }}>
      <Link href="/search" style={{ color: 'var(--text2)', fontSize: 13, textDecoration: 'none', display: 'inline-block', marginBottom: 16 }}>
        ← Back to Search
      </Link>

      {/* Header */}
      <div style={{ ...cardStyle, padding: '20px', marginBottom: 20 }}>
        <div className="card-header-row" style={{ marginBottom: 0 }}>
          <div style={{ flex: 1, minWidth: 0 }}>
            <p style={{ margin: '0 0 4px', fontSize: 12, color: 'var(--text2)', textTransform: 'uppercase', letterSpacing: '0.6px' }}>
              {product.brand} · {product.category}
            </p>
            <h1 style={{ margin: '0 0 12px', fontSize: 'clamp(20px, 5vw, 26px)', fontWeight: 800, color: 'var(--text)', lineHeight: 1.25 }}>
              {product.product_name}
            </h1>
            <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap' }}>
              <span className="badge badge-amber">
                ⭐ {product.rating}/5 · {product.review_count?.toLocaleString()} reviews
              </span>
              <span className={product.review_trust_score >= 80 ? 'badge badge-green' : 'badge badge-amber'}>
                Trust {product.review_trust_score?.toFixed(0)}/100
              </span>
              {trendData?.indicator && (
                <span className="badge badge-blue">{String(trendData.indicator)}</span>
              )}
              {product.availability && (
                <span className="badge badge-green">{product.availability}</span>
              )}
            </div>
          </div>

          <div className="card-price-block">
            <div style={{ fontSize: 11, color: 'var(--text2)', marginBottom: 2 }}>
              {storeData ? `Lowest across ${storeData.stores.length} sites (${storeData.best_store})` : 'Listed Price'}
            </div>
            <div style={{ fontSize: 30, fontWeight: 800, color: '#22c55e', lineHeight: 1.1 }}>
              ₹{(storeData?.lowest_price ?? product.price)?.toLocaleString('en-IN')}
            </div>
            {product.original_price > product.price && (
              <div style={{ fontSize: 13, color: 'var(--text2)', marginTop: 4 }}>
                <span style={{ textDecoration: 'line-through' }}>₹{product.original_price?.toLocaleString('en-IN')}</span>
                {' '}<span style={{ color: '#22c55e', fontWeight: 700 }}>{product.discount?.toFixed(0)}% off</span>
              </div>
            )}
            <div style={{ marginTop: 14, display: 'flex', gap: 8, flexWrap: 'wrap' }}>
              <Link href={`/compare?ids=${product.id}`} className="btn btn-secondary">
                ⇄ Compare
              </Link>
              <Link href={`/alerts?productId=${product.id}`} className="btn btn-secondary">
                🔔 Price Alert
              </Link>
              {product.source_url && (
                <a href={product.source_url} target="_blank" rel="noreferrer" className="btn btn-primary">
                  Official Site ↗
                </a>
              )}
            </div>
          </div>
        </div>
      </div>

      {/* Buy / Wait Prediction + Best Cross-Store Deal Banners */}
      {priceData?.buy_recommendation && (
        <div style={{
          background: String(priceData.buy_recommendation) === 'BUY_NOW'
            ? 'var(--green-bg)'
            : String(priceData.buy_recommendation) === 'WAIT'
            ? 'var(--amber-bg)'
            : 'var(--accent-soft)',
          border: `1px solid ${
            String(priceData.buy_recommendation) === 'BUY_NOW'
              ? 'rgba(34,197,94,0.3)'
              : String(priceData.buy_recommendation) === 'WAIT'
              ? 'rgba(245,158,11,0.3)'
              : 'rgba(99,102,241,0.3)'
          }`,
          borderRadius: 12,
          padding: '13px 18px',
          marginBottom: 14,
          display: 'flex',
          justifyContent: 'space-between',
          alignItems: 'center',
          flexWrap: 'wrap',
          gap: 12,
        }}>
          <div>
            <div style={{
              fontSize: 13, fontWeight: 800,
              color: String(priceData.buy_recommendation) === 'BUY_NOW'
                ? 'var(--green)'
                : String(priceData.buy_recommendation) === 'WAIT'
                ? 'var(--amber)'
                : 'var(--accent2)',
            }}>
              {String(priceData.buy_recommendation).replace('_', ' ')} PREDICTION
            </div>
            <div style={{ fontSize: 12, color: 'var(--text)', marginTop: 2 }}>
              {(priceData.buy_reason as string) || 'Live market price & trust signals evaluated'}
            </div>
          </div>
          <span className={String(priceData.buy_recommendation) === 'BUY_NOW' ? 'badge badge-green' : 'badge badge-blue'}>
            {Math.round((Number(priceData.buy_confidence) || 0.7) * 100)}% confidence
          </span>
        </div>
      )}

      {/* Best Cross-Store Deal Summary Banner */}
      {storeData && storeData.stores.length > 0 && (
        <div style={{
          background: 'linear-gradient(135deg, rgba(34,197,94,0.12), rgba(16,185,129,0.06))',
          border: '1px solid rgba(34,197,94,0.3)',
          borderRadius: 12,
          padding: '14px 18px',
          marginBottom: 22,
          display: 'flex',
          justifyContent: 'space-between',
          alignItems: 'center',
          flexWrap: 'wrap',
          gap: 12,
        }}>
          <div>
            <div style={{ fontSize: 13, fontWeight: 700, color: 'var(--green)' }}>
              ✓ Best Price Found on {storeData.best_store}: ₹{storeData.lowest_price.toLocaleString('en-IN')}
            </div>
            <div style={{ fontSize: 12, color: 'var(--text)', marginTop: 2 }}>
              Compared across {storeData.stores.length} shopping {storeData.stores.length === 1 ? 'site' : 'sites'} (highest ₹{storeData.highest_price.toLocaleString('en-IN')})
            </div>
          </div>
          {storeData.max_savings > 0 && (
            <span className="badge badge-green" style={{ fontSize: 12, padding: '6px 12px' }}>
              Save up to ₹{storeData.max_savings.toLocaleString('en-IN')}
            </span>
          )}
        </div>
      )}

      {/* Tabs */}
      <div style={{ display: 'flex', gap: 4, borderBottom: '1px solid var(--border)', marginBottom: 22, overflowX: 'auto', WebkitOverflowScrolling: 'touch' }}>
        {tabs.map(t => (
          <button key={t.key} onClick={() => setTab(t.key)} style={{
            padding: '10px 14px', border: 'none', background: 'none', cursor: 'pointer',
            fontWeight: tab === t.key ? 700 : 500, fontSize: 13, whiteSpace: 'nowrap', flexShrink: 0,
            color: tab === t.key ? '#818cf8' : 'var(--text2)',
            borderBottom: tab === t.key ? '2px solid #818cf8' : '2px solid transparent',
          }}>
            {t.label}
          </button>
        ))}
      </div>

      {/* Cross-Store Price Comparison Tab */}
      {tab === 'stores' && !storeData && (
        <div style={cardStyle}>
          <p style={{ margin: 0, fontSize: 13, color: 'var(--text2)' }}>
            Live cross-store prices are temporarily unavailable. Use the Official Site link above or refresh in a moment.
          </p>
        </div>
      )}
      {tab === 'stores' && storeData && (
        <div style={{ display: 'flex', flexDirection: 'column', gap: 20 }}>
          <div style={cardStyle}>
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 16, flexWrap: 'wrap', gap: 8 }}>
              <div>
                <h2 style={{ margin: '0 0 4px', fontSize: 16, fontWeight: 700, color: 'var(--text)' }}>
                  Live Verified Store Prices
                </h2>
                <p style={{ margin: 0, fontSize: 12, color: 'var(--text2)' }}>
                  Fetched live across Indian shopping portals. Click any store button to open that exact product page.
                </p>
              </div>
              <span className="badge badge-green">LIVE DATA</span>
            </div>

            {storeData.stores.length === 0 ? (
              <p style={{ margin: 0, fontSize: 13, color: 'var(--text2)' }}>
                No multi-store price matches returned right now. Use the direct site search links below.
              </p>
            ) : (
            <>
            <div className="desktop-only" style={{ overflowX: 'auto' }}>
              <table style={{ width: '100%', borderCollapse: 'collapse' }}>
                <thead>
                  <tr style={{ borderBottom: '1px solid var(--border)', textAlign: 'left' }}>
                    {['Shopping Site', 'Matched Product', 'Effective Price', 'Seller & Delivery', 'Direct Link'].map(h => (
                      <th key={h} style={{ padding: '10px 12px', fontSize: 11, fontWeight: 700, color: 'var(--text2)', textTransform: 'uppercase', letterSpacing: '0.5px' }}>
                        {h}
                      </th>
                    ))}
                  </tr>
                </thead>
                <tbody>
                  {storeData.stores.map((s) => {
                    const isBest = s.badge === 'BEST_DEAL';
                    return (
                      <tr key={s.store_name} style={{
                        borderBottom: '1px solid var(--border)',
                        background: isBest ? 'rgba(34,197,94,0.06)' : 'transparent',
                      }}>
                        <td style={{ padding: '14px 12px', fontSize: 14, fontWeight: 700, color: 'var(--text)' }}>
                          <a href={s.store_url} target="_blank" rel="noreferrer" style={{ color: 'var(--accent-text)' }}>
                            {s.store_name} ↗
                          </a>
                          <div style={{ display: 'flex', gap: 6, marginTop: 4 }}>
                            {s.badge === 'BEST_DEAL' && <span className="badge badge-green">BEST DEAL</span>}
                            {s.badge === 'OFFICIAL' && <span className="badge badge-blue">OFFICIAL</span>}
                            {!s.in_stock && <span className="badge badge-red">OUT OF STOCK</span>}
                          </div>
                        </td>
                        <td style={{ padding: '14px 12px', fontSize: 12, color: 'var(--text)', maxWidth: 260 }}>
                          {s.matched_title || product.product_name}
                        </td>
                        <td style={{ padding: '14px 12px' }}>
                          <div style={{ fontSize: 17, fontWeight: 800, color: isBest ? 'var(--green)' : 'var(--text)' }}>
                            ₹{s.effective_price.toLocaleString('en-IN')}
                          </div>
                          {s.price_diff_from_lowest > 0 && (
                            <div style={{ fontSize: 11, color: '#f59e0b' }}>
                              +₹{s.price_diff_from_lowest.toLocaleString('en-IN')} more
                            </div>
                          )}
                        </td>
                        <td style={{ padding: '14px 12px', fontSize: 12, color: 'var(--text2)' }}>
                          <div>⭐ {s.seller_rating}/5</div>
                          <div>Est. {s.delivery_estimate}</div>
                        </td>
                        <td style={{ padding: '14px 12px' }}>
                          <a
                            href={s.store_url}
                            target="_blank"
                            rel="noreferrer"
                            className={isBest ? 'btn btn-primary' : 'btn btn-secondary'}
                            style={{ padding: '7px 12px', fontSize: 12 }}
                          >
                            Open Product ↗
                          </a>
                        </td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>

            <div className="mobile-only">
              <div style={{ display: 'flex', flexDirection: 'column', gap: 10 }}>
                {storeData.stores.map((s) => {
                  const isBest = s.badge === 'BEST_DEAL';
                  return (
                    <div key={s.store_name} style={{
                      border: `1px solid ${isBest ? 'rgba(34,197,94,0.35)' : 'var(--border)'}`,
                      background: isBest ? 'rgba(34,197,94,0.06)' : 'var(--surface2)',
                      borderRadius: 12, padding: 14,
                    }}>
                      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start', gap: 10, marginBottom: 6 }}>
                        <div>
                          <div style={{ fontSize: 14, fontWeight: 700, color: 'var(--text)' }}>{s.store_name}</div>
                          <div style={{ display: 'flex', gap: 6, flexWrap: 'wrap', marginTop: 4 }}>
                            {s.badge === 'BEST_DEAL' && <span className="badge badge-green">BEST DEAL</span>}
                            {s.badge === 'OFFICIAL' && <span className="badge badge-blue">OFFICIAL</span>}
                            {!s.in_stock && <span className="badge badge-red">OUT OF STOCK</span>}
                          </div>
                        </div>
                        <div style={{ textAlign: 'right' }}>
                          <div style={{ fontSize: 18, fontWeight: 800, color: isBest ? 'var(--green)' : 'var(--text)' }}>
                            ₹{s.effective_price.toLocaleString('en-IN')}
                          </div>
                          {s.price_diff_from_lowest > 0 && (
                            <div style={{ fontSize: 11, color: '#f59e0b' }}>
                              +₹{s.price_diff_from_lowest.toLocaleString('en-IN')} more
                            </div>
                          )}
                        </div>
                      </div>
                      <div style={{ fontSize: 12, color: 'var(--text2)', marginBottom: 10, lineHeight: 1.4 }}>
                        {s.matched_title || product.product_name}
                      </div>
                      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: 10 }}>
                        <span style={{ fontSize: 12, color: 'var(--text2)' }}>
                          ⭐ {s.seller_rating}/5 · {s.delivery_estimate}
                        </span>
                        <a
                          href={s.store_url}
                          target="_blank"
                          rel="noreferrer"
                          className={isBest ? 'btn btn-primary' : 'btn btn-secondary'}
                          style={{ padding: '7px 12px', fontSize: 12 }}
                        >
                          Open ↗
                        </a>
                      </div>
                    </div>
                  );
                })}
              </div>
            </div>
            </>
            )}
          </div>

          {storeData.external_links && storeData.external_links.length > 0 && (
            <div style={cardStyle}>
              <h3 style={{ margin: '0 0 6px', fontSize: 14, fontWeight: 700, color: 'var(--text)' }}>
                Check Directly on Other Shopping Sites
              </h3>
              <p style={{ margin: '0 0 14px', fontSize: 12, color: 'var(--text2)' }}>
                Sites like Flipkart, Meesho, and Ajio block automated server price queries—click below to open this product search directly on each site in 1 click.
              </p>
              <div style={{ display: 'flex', flexWrap: 'wrap', gap: 10 }}>
                {storeData.external_links.map(link => (
                  <a
                    key={link.store_name}
                    href={link.url}
                    target="_blank"
                    rel="noreferrer"
                    className="btn btn-secondary"
                    style={{ fontSize: 13 }}
                  >
                    {link.store_name} ↗
                  </a>
                ))}
              </div>
            </div>
          )}
        </div>
      )}

      {/* Overview tab */}
      {tab === 'overview' && (
        <div className="two-col-grid">
          <div style={cardStyle}>
            <h3 style={{ margin: '0 0 14px', fontSize: 13, fontWeight: 700, color: 'var(--text2)', textTransform: 'uppercase', letterSpacing: 1 }}>
              Specifications
            </h3>
            {Object.entries(product.specifications || {}).length > 0 ? (
              Object.entries(product.specifications || {}).map(([k, v]) => (
                <div key={k} style={{ display: 'flex', justifyContent: 'space-between', padding: '8px 0', borderBottom: '1px solid var(--border)', fontSize: 13 }}>
                  <span style={{ color: 'var(--text2)', textTransform: 'capitalize' }}>{k}</span>
                  <span style={{ fontWeight: 600, color: 'var(--text)' }}>{v}</span>
                </div>
              ))
            ) : (
              <p style={{ fontSize: 13, color: 'var(--text2)', margin: 0 }}>
                Detailed specifications are not exposed in the store summary — check the live store link above.
              </p>
            )}
          </div>
          <div style={{ display: 'flex', flexDirection: 'column', gap: 16 }}>
            <div style={cardStyle}>
              <h3 style={{ margin: '0 0 14px', fontSize: 13, fontWeight: 700, color: 'var(--text2)', textTransform: 'uppercase', letterSpacing: 1 }}>
                Seller &amp; Shipping
              </h3>
              {product.seller?.name && <div style={{ fontSize: 13, marginBottom: 6 }}><span style={{ color: 'var(--text2)' }}>Seller: </span>{String(product.seller.name)}</div>}
              {product.shipping?.free !== undefined && <div style={{ fontSize: 13, marginBottom: 6, color: '#4ade80', fontWeight: 600 }}>✓ Free shipping</div>}
              {product.shipping?.estimated_days && <div style={{ fontSize: 13, color: 'var(--text2)' }}>Delivery: {String(product.shipping.estimated_days)} days</div>}
              {product.return_policy?.days && <div style={{ fontSize: 13, color: 'var(--text2)', marginTop: 6 }}>Returns: {String(product.return_policy.days)} day {String(product.return_policy.type)}</div>}
            </div>
            <div style={cardStyle}>
              <h3 style={{ margin: '0 0 10px', fontSize: 13, fontWeight: 700, color: 'var(--text2)', textTransform: 'uppercase', letterSpacing: 1 }}>
                Data Source
              </h3>
              <p style={{ fontSize: 13, color: 'var(--text2)', margin: 0 }}>{product.source}</p>
              <p style={{ fontSize: 12, color: 'var(--text2)', margin: '6px 0 0' }}>
                Data confidence: {product.data_confidence?.toFixed(0)}%
              </p>
            </div>
          </div>
        </div>
      )}

      {/* Price tab */}
      {tab === 'price' && priceData && (
        <div style={cardStyle}>
          <h3 style={{ margin: '0 0 20px', fontSize: 15, fontWeight: 700 }}>Price Intelligence — 30 Day History</h3>
          <div style={{ display: 'flex', gap: 28, marginBottom: 20, flexWrap: 'wrap' }}>
            {[
              { label: 'Current', value: `₹${(priceData.current_price as number)?.toLocaleString('en-IN')}` },
              { label: '30d Average', value: `₹${(priceData.average_price as number)?.toLocaleString('en-IN')}` },
              { label: 'Lowest Observed', value: `₹${(priceData.lowest_observed_price as number)?.toLocaleString('en-IN')}` },
              { label: 'Trend', value: (priceData.price_trend as string)?.toUpperCase() },
            ].map(s => (
              <div key={s.label}>
                <div style={{ fontSize: 11, color: 'var(--text2)' }}>{s.label}</div>
                <div style={{ fontSize: 18, fontWeight: 700, color: 'var(--text)' }}>{s.value}</div>
              </div>
            ))}
          </div>
          <ResponsiveContainer width="100%" height={220}>
            <LineChart data={(priceData.history as { date: string; price: number }[])?.slice(-30)}>
              <CartesianGrid strokeDasharray="3 3" stroke="var(--border)" />
              <XAxis dataKey="date" tick={{ fontSize: 10, fill: '#a0a0b8' }} tickFormatter={v => v?.slice(5)} interval={4} />
              <YAxis tick={{ fontSize: 11, fill: '#a0a0b8' }} tickFormatter={v => `₹${(v / 1000).toFixed(0)}k`} />
              <Tooltip
                contentStyle={{ background: 'var(--surface)', border: '1px solid var(--border2)', borderRadius: 8, color: 'var(--text)' }}
                formatter={(v: number) => `₹${v?.toLocaleString('en-IN')}`}
              />
              <Line type="monotone" dataKey="price" stroke="#6366f1" strokeWidth={2.5} dot={{ r: 4 }} activeDot={{ r: 6 }} />
            </LineChart>
          </ResponsiveContainer>
          {(priceData.history as unknown[])?.length <= 1 && (
            <p style={{ fontSize: 12, color: 'var(--text2)', marginTop: 10 }}>
              1 live price snapshot recorded today — check back as prices update to see multi-day trend lines.
            </p>
          )}
        </div>
      )}

      {/* Reviews tab */}
      {tab === 'reviews' && reviewData && (
        <div style={cardStyle}>
          <h3 style={{ margin: '0 0 20px', fontSize: 15, fontWeight: 700 }}>Review Intelligence</h3>
          <div style={{ display: 'flex', gap: 28, marginBottom: 20, flexWrap: 'wrap' }}>
            <div><div style={{ fontSize: 11, color: 'var(--text2)' }}>Trust Score</div><div style={{ fontSize: 24, fontWeight: 800, color: 'var(--accent2)' }}>{(reviewData.trust_score as number)?.toFixed(0)}/100</div></div>
            <div><div style={{ fontSize: 11, color: 'var(--text2)' }}>Positive</div><div style={{ fontSize: 24, fontWeight: 800, color: 'var(--green)' }}>{((reviewData.sentiment_positive as number) * 100)?.toFixed(0)}%</div></div>
            <div><div style={{ fontSize: 11, color: 'var(--text2)' }}>Negative</div><div style={{ fontSize: 24, fontWeight: 800, color: 'var(--red)' }}>{((reviewData.sentiment_negative as number) * 100)?.toFixed(0)}%</div></div>
            <div><div style={{ fontSize: 11, color: 'var(--text2)' }}>Suspicious Flags</div><div style={{ fontSize: 24, fontWeight: 800, color: 'var(--amber)' }}>{reviewData.suspicious_review_count as number}</div></div>
          </div>
          {(reviewData.common_pros as string[])?.length > 0 && (
            <div style={{ marginBottom: 14 }}>
              <p style={{ fontSize: 13, fontWeight: 700, margin: '0 0 8px' }}>Most praised features:</p>
              <div style={{ display: 'flex', gap: 6, flexWrap: 'wrap' }}>
                {(reviewData.common_pros as string[]).map(p => <span key={p} className="badge badge-green">{p}</span>)}
              </div>
            </div>
          )}
          <p style={{ fontSize: 13, color: 'var(--text)', lineHeight: 1.7 }}>{reviewData.analysis_summary as string}</p>
          {(reviewData.suspicious_review_count as number) > 0 && (
            <div style={{ background: 'rgba(245,158,11,0.1)', border: '1px solid rgba(245,158,11,0.25)', borderRadius: 8, padding: '10px 14px', marginTop: 16, fontSize: 13, color: '#fbbf24' }}>
              ⚠ <strong>{reviewData.suspicious_review_count as number}</strong> review(s) flagged as potentially suspicious (short, unverified, extreme rating).
            </div>
          )}
        </div>
      )}

      {/* Sustainability tab */}
      {tab === 'sustainability' && sustainData && (
        <div style={cardStyle}>
          <h3 style={{ margin: '0 0 20px', fontSize: 15, fontWeight: 700 }}>Sustainability Score</h3>
          <div style={{ fontSize: 36, fontWeight: 800, color: 'var(--green)', marginBottom: 20 }}>
            {(sustainData.overall_score as number)?.toFixed(0)}<span style={{ fontSize: 16, color: 'var(--text2)' }}>/100</span>
          </div>
          {[
            { label: 'Energy Efficiency', value: sustainData.energy_efficiency_score as number, color: 'var(--accent2)' },
            { label: 'Repairability', value: sustainData.repairability_score as number, color: 'var(--purple)' },
            { label: 'Recyclability', value: sustainData.recyclability_score as number, color: 'var(--green)' },
          ].map(s => (
            <div key={s.label} style={{ marginBottom: 12 }}>
              <div style={{ display: 'flex', justifyContent: 'space-between', fontSize: 13, marginBottom: 4 }}>
                <span style={{ color: 'var(--text2)' }}>{s.label}</span>
                <span style={{ fontWeight: 700, color: s.color }}>{s.value?.toFixed(0)}</span>
              </div>
              <div style={{ height: 6, background: 'var(--chip-bg)', borderRadius: 3 }}>
                <div style={{ height: '100%', width: `${s.value}%`, background: s.color, borderRadius: 3 }} />
              </div>
            </div>
          ))}
          <div style={{ marginTop: 20 }}>
            <p style={{ fontSize: 13, fontWeight: 700, margin: '0 0 8px' }}>Evidence:</p>
            {(sustainData.evidence as string[]).map(e => (
              <div key={e} style={{ fontSize: 13, color: 'var(--text)', marginBottom: 4 }}>{e}</div>
            ))}
          </div>
        </div>
      )}
    </main>
  );
}
