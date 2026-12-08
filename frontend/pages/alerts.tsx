import { useState, useEffect, useRef } from 'react';
import { useRouter } from 'next/router';
import Link from 'next/link';
import { getPriceAlerts, createPriceAlert, deletePriceAlert, listProducts, getProduct } from '../services/api';

type Alert = {
  id: string; product_id: string; product_name?: string | null;
  brand?: string | null; current_price?: number | null;
  target_price: number;
  currency: string; is_active: boolean; triggered: boolean;
  lowest_store_price?: number | null; best_store?: string | null;
  created_at?: string;
};

type Product = { id: string; product_name: string; brand: string; price: number; currency: string };

export default function AlertsPage() {
  const router = useRouter();
  const [alerts, setAlerts] = useState<Alert[]>([]);
  const [products, setProducts] = useState<Product[]>([]);
  const [selectedProduct, setSelectedProduct] = useState('');
  const [targetPrice, setTargetPrice] = useState('');
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');
  const fetchedPidRef = useRef<string>('');

  const fetchData = async () => {
    setLoading(true);
    try {
      const [a, p] = await Promise.all([getPriceAlerts(), listProducts()]);
      setAlerts(a); setProducts(p);
    } catch {
      setError('Could not load price alerts right now.');
    } finally { setLoading(false); }
  };

  useEffect(() => { fetchData(); }, []);

  useEffect(() => {
    const pid = router.query.productId as string;
    if (!pid) return;
    setSelectedProduct(pid);
    if (fetchedPidRef.current === pid) return;
    fetchedPidRef.current = pid;
    getProduct(pid).then(prod => {
      if (prod?.id) {
        setProducts(prev => prev.some(x => x.id === prod.id) ? prev : [prod, ...prev]);
      }
    }).catch(() => {});
  }, [router.query.productId]);

  const handleCreate = async () => {
    if (!selectedProduct || !targetPrice) { setError('Select a product and enter a target price.'); return; }
    const price = parseFloat(targetPrice);
    if (isNaN(price) || price <= 0) { setError('Enter a valid positive price.'); return; }
    try {
      await createPriceAlert(selectedProduct, price);
      setSelectedProduct(''); setTargetPrice(''); setError('');
      fetchData();
    } catch (e: unknown) {
      const detail = (e as { response?: { data?: { detail?: string } } })?.response?.data?.detail;
      setError(detail || 'Failed to create alert. Please try again.');
    }
  };

  const handleDelete = async (id: string) => {
    try { await deletePriceAlert(id); fetchData(); }
    catch { setError('Failed to delete alert. Please try again.'); }
  };

  const getProductName = (alert: Alert) =>
    alert.product_name || products.find(p => p.id === alert.product_id)?.product_name || 'Tracked Product';
  const getCurrentPrice = (alert: Alert) =>
    alert.current_price ?? products.find(p => p.id === alert.product_id)?.price;
  const getSelectedCurrentPrice = (id: string) =>
    products.find(p => p.id === id)?.price;

  return (
    <main className="page-container" style={{ maxWidth: 820 }}>
      <h1 style={{ fontSize: 'clamp(22px, 5vw, 28px)', fontWeight: 800, marginBottom: 8 }}>Price Alerts</h1>
      <p style={{ color: 'var(--text2)', fontSize: 14, marginBottom: 24 }}>
        Set a target price and track drops across listed &amp; cross-store prices.
      </p>

      {/* Create alert */}
      <div style={{
        background: 'var(--card-bg)', border: '1px solid var(--border)',
        borderRadius: 14, padding: 24, marginBottom: 24,
      }}>
        <h2 style={{ fontSize: 15, fontWeight: 700, margin: '0 0 16px' }}>Create New Alert</h2>
        {error && (
          <div style={{ background: 'rgba(239,68,68,0.1)', border: '1px solid rgba(239,68,68,0.25)', borderRadius: 8, padding: '8px 12px', marginBottom: 12, fontSize: 13, color: '#f87171' }}>
            {error}
          </div>
        )}
        <div style={{ display: 'flex', gap: 12, flexWrap: 'wrap' }}>
          <select
            value={selectedProduct}
            onChange={e => setSelectedProduct(e.target.value)}
            className="input"
            style={{ flex: '2 1 220px', minWidth: 0, maxWidth: '100%' }}
          >
            <option value="" style={{ background: 'var(--surface)', color: 'var(--text)' }}>— Select a product —</option>
            {products.map(p => (
              <option key={p.id} value={p.id} style={{ background: 'var(--surface)', color: 'var(--text)' }}>
                {p.product_name} (Current: ₹{p.price?.toLocaleString('en-IN')})
              </option>
            ))}
          </select>
          <input
            type="number"
            value={targetPrice}
            onChange={e => setTargetPrice(e.target.value)}
            placeholder="Target price (₹)"
            className="input"
            style={{ flex: '1 1 140px', minWidth: 0 }}
          />
          <button onClick={handleCreate} className="btn btn-primary" style={{ justifyContent: 'center' }}>
            Set Alert
          </button>
        </div>
        {selectedProduct && getSelectedCurrentPrice(selectedProduct) && (
          <p style={{ fontSize: 12, color: 'var(--text2)', marginTop: 10 }}>
            Current price: <strong>₹{getSelectedCurrentPrice(selectedProduct)?.toLocaleString('en-IN')}</strong>.
            {targetPrice && parseFloat(targetPrice) < (getSelectedCurrentPrice(selectedProduct) || 0)
              ? ' ✓ Target is below current price — alert will trigger when price reaches target.'
              : ' Enter a price below current or matching a cross-store deal.'}
          </p>
        )}
      </div>

      {/* Existing alerts */}
      <h2 style={{ fontSize: 16, fontWeight: 700, marginBottom: 14 }}>Your Alerts</h2>
      {loading && <p style={{ color: 'var(--text2)', fontSize: 14 }}>Loading alerts…</p>}

      {!loading && alerts.length === 0 && (
        <div style={{ textAlign: 'center', padding: '40px 0', color: 'var(--text2)', background: 'var(--card-bg)', borderRadius: 14, border: '1.5px dashed var(--border2)' }}>
          <div style={{ fontSize: 36, marginBottom: 8 }}>🔔</div>
          <p style={{ fontSize: 14, marginBottom: 8 }}>No alerts yet. Set your first price alert above.</p>
          <Link href="/search" style={{ color: 'var(--accent2)', fontSize: 13 }}>Search for products →</Link>
        </div>
      )}

      <div style={{ display: 'flex', flexDirection: 'column', gap: 10 }}>
        {alerts.map(alert => {
          const currentPrice = getCurrentPrice(alert);
          const effectiveLowest = alert.lowest_store_price ?? currentPrice;
          const triggered = alert.triggered || (effectiveLowest !== undefined && effectiveLowest <= alert.target_price);
          return (
            <div key={alert.id} style={{
              background: triggered ? 'rgba(34,197,94,0.08)' : 'var(--card-bg)',
              border: `1px solid ${triggered ? 'rgba(34,197,94,0.3)' : 'var(--border)'}`,
              borderRadius: 12, padding: '16px 20px',
              display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: 12, flexWrap: 'wrap',
            }}>
              <div>
                <Link href={`/product/${alert.product_id}`} style={{ fontWeight: 700, fontSize: 14, color: 'var(--text)' }}>
                  {getProductName(alert)}
                </Link>
                <div style={{ fontSize: 13, color: 'var(--text2)', marginTop: 4 }}>
                  Target: <strong style={{ color: '#4ade80' }}>₹{alert.target_price?.toLocaleString('en-IN')}</strong>
                  {currentPrice && <> · Listed: <strong>₹{currentPrice?.toLocaleString('en-IN')}</strong></>}
                  {alert.lowest_store_price && alert.best_store && (
                    <> · Best Store ({alert.best_store}): <strong style={{ color: 'var(--accent2)' }}>₹{alert.lowest_store_price.toLocaleString('en-IN')}</strong></>
                  )}
                </div>
                {triggered && (
                  <div className="badge badge-green" style={{ marginTop: 8 }}>
                    🎉 Target price reached!
                  </div>
                )}
              </div>
              <div style={{ display: 'flex', gap: 8, alignItems: 'center' }}>
                <span className={alert.is_active ? 'badge badge-green' : 'badge badge-surface'}>
                  {alert.is_active ? 'Active' : 'Inactive'}
                </span>
                <button
                  onClick={() => handleDelete(alert.id)}
                  style={{ background: 'rgba(239,68,68,0.15)', color: '#f87171', border: '1px solid rgba(239,68,68,0.3)', padding: '6px 12px', borderRadius: 8, cursor: 'pointer', fontSize: 12, fontWeight: 600 }}
                >
                  Remove
                </button>
              </div>
            </div>
          );
        })}
      </div>
    </main>
  );
}
