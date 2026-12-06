import { useEffect } from 'react';
import { useRouter } from 'next/router';
import Link from 'next/link';
import { BrandLogo } from '../components/BrandLogo';

export default function LoginPage() {
  const router = useRouter();

  useEffect(() => {
    if (typeof window !== 'undefined') {
      localStorage.removeItem('intellishop_token');
    }
    const timer = setTimeout(() => {
      router.replace('/');
    }, 1200);
    return () => clearTimeout(timer);
  }, [router]);

  return (
    <main style={{ maxWidth: 480, margin: '80px auto', padding: '0 24px', textAlign: 'center', color: 'var(--text)' }}>
      <div style={{
        background: 'var(--card-bg)', border: '1px solid rgba(34,197,94,0.3)',
        borderRadius: 16, padding: '36px 28px', boxShadow: 'var(--shadow)',
      }}>
        <div style={{ display: 'flex', justifyContent: 'center', marginBottom: 14 }}>
          <BrandLogo size={48} />
        </div>
        <h1 style={{ fontSize: 22, fontWeight: 800, marginBottom: 8 }}>
          100% Free &amp; Open Access
        </h1>
        <p style={{ color: 'var(--text2)', fontSize: 14, lineHeight: 1.6, marginBottom: 22 }}>
          No sign-in or account required! Every feature — AI Search, AI Chat, Store Comparisons, Lists, and Price Alerts — is unlocked for everyone.
        </p>
        <Link href="/" style={{
          display: 'inline-block', padding: '10px 22px', borderRadius: 10,
          background: 'rgba(99,102,241,0.9)', color: 'white',
          fontWeight: 700, fontSize: 14, textDecoration: 'none',
        }}>
          Go to Home →
        </Link>
      </div>
    </main>
  );
}
