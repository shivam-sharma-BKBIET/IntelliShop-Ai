import { useState } from 'react';
import Link from 'next/link';

type Product = Record<string, unknown>;

interface Props {
  product: Product;
  extended?: boolean;
  onCompareToggle?: (id: string) => void;
  isComparing?: boolean;
}

const BUY_COLORS: Record<string, { bg: string; color: string }> = {
  BUY_NOW: { bg: '#d1fae5', color: '#065f46' },
  WAIT: { bg: '#fef3c7', color: '#92400e' },
  MONITOR: { bg: '#e0f2fe', color: '#0c4a6e' },
  BUY_BELOW: { bg: '#f3e8ff', color: '#6b21a8' },
};

const TREND_LABELS: Record<string, string> = {
  TRENDING: '🔥 Trending',
  RISING: '📈 Rising',
  STABLE: '➡ Stable',
  DECLINING: '📉 Declining',
};

export default function ProductCard({ product, extended, onCompareToggle, isComparing }: Props) {
  const [showSpecs, setShowSpecs] = useState(false);
  const buyRec = String(product._buy_rec || 'MONITOR');
  const buyColors = BUY_COLORS[buyRec] || BUY_COLORS.MONITOR;
  const trend = String(product._trend_indicator || '');
  const label = product._label as string | undefined;
  const explanation = product._explanation as Record<string, unknown> | undefined;
  const specs = product.specifications as Record<string, string> | undefined;

  return (
    <div style={{
      background: 'white', border: label ? '2px solid #3b82f6' : '1px solid #e5e7eb',
      borderRadius: '12px', padding: '20px', position: 'relative',
    }}>
      {/* Label badge */}
      {label && (
        <div style={{
          position: 'absolute', top: '-1px', left: '20px',
          background: '#3b82f6', color: 'white', padding: '3px 14px',
          borderRadius: '0 0 8px 8px', fontSize: '11px', fontWeight: 700, letterSpacing: '0.5px',
        }}>
          {label}
        </div>
      )}

      <div style={{ display: 'flex', gap: '20px', flexWrap: 'wrap', paddingTop: label ? '16px' : '0' }}>
        {/* Product info */}
        <div style={{ flex: 1, minWidth: '240px' }}>
          <div style={{ display: 'flex', alignItems: 'flex-start', gap: '10px', marginBottom: '8px' }}>
            <div>
              <h3 style={{ margin: '0 0 4px', fontSize: '17px', fontWeight: 700 }}>
                {String(product.product_name)}
              </h3>
              <p style={{ margin: 0, color: '#57606a', fontSize: '13px' }}>
                {product.brand && <span style={{ marginRight: '8px' }}>{String(product.brand)}</span>}
                {product.category && <span style={{ background: '#f3f4f6', padding: '2px 8px', borderRadius: '4px' }}>{String(product.category)}</span>}
              </p>
            </div>
          </div>

          {/* Price */}
          <div style={{ marginBottom: '12px' }}>
            <span style={{ fontSize: '26px', fontWeight: 800, color: '#1f2328' }}>
              {String(product.currency || 'INR')} {Number(product.price).toLocaleString()}
            </span>
            {Boolean(product.original_price) && Number(product.original_price) > Number(product.price) && (
              <>
                <span style={{ marginLeft: '8px', color: '#9ca3af', textDecoration: 'line-through', fontSize: '15px' }}>
                  ₹{Number(product.original_price).toLocaleString()}
                </span>
                <span style={{ marginLeft: '8px', color: '#059669', fontWeight: 600, fontSize: '13px' }}>
                  {String(product.discount ?? 0)}% off
                </span>
              </>
            )}
          </div>

          {/* Rating + availability */}
          <div style={{ display: 'flex', gap: '16px', alignItems: 'center', marginBottom: '12px', flexWrap: 'wrap' }}>
            {product.rating && (
              <span style={{ background: '#fef3c7', color: '#92400e', padding: '3px 10px', borderRadius: '20px', fontSize: '13px', fontWeight: 600 }}>
                ⭐ {String(product.rating)} ({product.review_count?.toLocaleString()} reviews)
              </span>
            )}
            {product.availability && (
              <span style={{ color: '#059669', fontSize: '13px', fontWeight: 500 }}>
                ✓ {String(product.availability)}
              </span>
            )}
            {trend && TREND_LABELS[trend] && (
              <span style={{
                background: trend === 'TRENDING' ? '#fee2e2' : '#f0fdf4',
                color: trend === 'TRENDING' ? '#991b1b' : '#166534',
                padding: '2px 8px', borderRadius: '20px', fontSize: '11px', fontWeight: 600,
              }}>
                {TREND_LABELS[trend]}
              </span>
            )}
          </div>

          {/* Scores */}
          <div style={{ display: 'flex', gap: '16px', flexWrap: 'wrap', marginBottom: '12px' }}>
            {product.review_trust_score && (
              <ScorePill label="Trust" value={Number(product.review_trust_score)} />
            )}
            {product.value_score && (
              <ScorePill label="Value" value={Number(product.value_score)} />
            )}
            {product._final_score && (
              <ScorePill label="Match" value={Number(product._final_score)} />
            )}
          </div>

          {/* Key specs */}
          {specs && Object.keys(specs).length > 0 && (
            <div style={{ marginBottom: '12px' }}>
              <button
                onClick={() => setShowSpecs(!showSpecs)}
                style={{ background: 'none', border: 'none', color: '#3b82d4', cursor: 'pointer', fontSize: '13px', padding: 0 }}
              >
                {showSpecs ? '▲ Hide specs' : '▼ View specs'}
              </button>
              {showSpecs && (
                <div style={{
                  display: 'grid', gridTemplateColumns: 'repeat(auto-fill, minmax(160px, 1fr))',
                  gap: '8px', marginTop: '10px',
                }}>
                  {Object.entries(specs).map(([k, v]) => (
                    <div key={k} style={{ background: '#f7f8fa', padding: '6px 10px', borderRadius: '6px', fontSize: '12px' }}>
                      <div style={{ color: '#57606a', textTransform: 'capitalize' }}>{k.replace(/_/g, ' ')}</div>
                      <div style={{ fontWeight: 600 }}>{v}</div>
                    </div>
                  ))}
                </div>
              )}
            </div>
          )}

          {/* Source */}
          <p style={{ margin: 0, fontSize: '11px', color: '#9ca3af' }}>
            Source: {String(product.source || 'Demo Data')} ·
            Confidence: {product.data_confidence ? `${product.data_confidence}%` : 'N/A'}
          </p>
        </div>

        {/* Right panel */}
        {extended && (
          <div style={{ minWidth: '220px', maxWidth: '260px' }}>
            {/* Buy recommendation */}
            {product._buy_rec && (
              <div style={{
                background: buyColors.bg, color: buyColors.color,
                borderRadius: '10px', padding: '14px', marginBottom: '14px',
              }}>
                <div style={{ fontWeight: 700, fontSize: '15px', marginBottom: '4px' }}>
                  {buyRec.replace(/_/g, ' ')}
                </div>
                <div style={{ fontSize: '12px', opacity: 0.85 }}>
                  {String(product._buy_reason || '')}
                </div>
                {product._buy_confidence && (
                  <div style={{ marginTop: '6px', fontSize: '11px' }}>
                    Confidence: {Math.round(Number(product._buy_confidence) * 100)}%
                  </div>
                )}
              </div>
            )}

            {/* Explanation */}
            {explanation?.why && (explanation.why as string[]).length > 0 && (
              <div style={{ marginBottom: '14px' }}>
                <p style={{ fontSize: '12px', fontWeight: 600, margin: '0 0 6px', color: '#374151' }}>Why recommended:</p>
                {(explanation.why as string[]).map((w, i) => (
                  <p key={i} style={{ fontSize: '12px', color: '#374151', margin: '0 0 4px' }}>✓ {w}</p>
                ))}
              </div>
            )}
            {explanation?.trade_offs && (explanation.trade_offs as string[]).length > 0 && (
              <div style={{ marginBottom: '14px' }}>
                <p style={{ fontSize: '12px', fontWeight: 600, margin: '0 0 6px', color: '#6b7280' }}>Trade-offs:</p>
                {(explanation.trade_offs as string[]).map((t, i) => (
                  <p key={i} style={{ fontSize: '12px', color: '#6b7280', margin: '0 0 4px' }}>△ {t}</p>
                ))}
              </div>
            )}

            {/* Actions */}
            <div style={{ display: 'flex', flexDirection: 'column', gap: '8px' }}>
              <Link href={`/product/${product.id}`} style={{
                background: '#3b82f6', color: 'white', padding: '9px',
                borderRadius: '8px', textDecoration: 'none', fontWeight: 600,
                fontSize: '13px', textAlign: 'center',
              }}>
                View Details
              </Link>
              {onCompareToggle && (
                <button
                  onClick={() => onCompareToggle(String(product.id))}
                  style={{
                    background: isComparing ? '#1e3a8a' : 'white',
                    color: isComparing ? 'white' : '#374151',
                    border: '1px solid #e5e7eb', padding: '9px',
                    borderRadius: '8px', cursor: 'pointer', fontWeight: 600, fontSize: '13px',
                  }}
                >
                  {isComparing ? '✓ In Compare' : '+ Compare'}
                </button>
              )}
            </div>
          </div>
        )}
      </div>
    </div>
  );
}

function ScorePill({ label, value }: { label: string; value: number }) {
  const pct = Math.min(100, Math.round(value));
  const color = pct >= 80 ? '#059669' : pct >= 60 ? '#d97706' : '#dc2626';
  return (
    <div style={{ display: 'flex', alignItems: 'center', gap: '6px', fontSize: '12px' }}>
      <span style={{ color: '#57606a' }}>{label}</span>
      <div style={{ width: '60px', height: '6px', background: '#e5e7eb', borderRadius: '3px', overflow: 'hidden' }}>
        <div style={{ width: `${pct}%`, height: '100%', background: color, borderRadius: '3px' }} />
      </div>
      <span style={{ color, fontWeight: 600 }}>{pct}</span>
    </div>
  );
}
