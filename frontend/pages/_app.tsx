import '../styles/globals.css';
import type { AppProps } from 'next/app';
import Head from 'next/head';
import Link from 'next/link';
import { useRouter } from 'next/router';
import { useState, useEffect } from 'react';
import { BrandLogo } from '../components/BrandLogo';
import { wakeBackend } from '../services/api';

const NAV_ITEMS = [
  { href: '/',          label: 'Home',            icon: '⌂' },
  { href: '/search',    label: 'Search',           icon: '⌕' },
  { href: '/dashboard', label: 'Dashboard',        icon: '⊞' },
  { href: '/compare',   label: 'Compare',          icon: '⇄' },
  { href: '/chat',      label: 'AI Chat',          icon: '◈' },
  { href: '/lists',     label: 'My Lists',         icon: '☰' },
  { href: '/alerts',    label: 'Alerts',           icon: '◉' },
];

function Navbar() {
  const router = useRouter();
  const [theme, setTheme] = useState<'dark' | 'light'>('dark');
  const [menuOpen, setMenuOpen] = useState(false);

  useEffect(() => {
    if (typeof window !== 'undefined') {
      localStorage.removeItem('intellishop_token');
      const saved = (localStorage.getItem('intellishop_theme') as 'dark' | 'light') || 'dark';
      setTheme(saved);
      document.documentElement.setAttribute('data-theme', saved);
    }
  }, []);

  useEffect(() => {
    setMenuOpen(false);
  }, [router.pathname]);

  const toggleTheme = () => {
    const next = theme === 'dark' ? 'light' : 'dark';
    setTheme(next);
    if (typeof window !== 'undefined') {
      localStorage.setItem('intellishop_theme', next);
      document.documentElement.setAttribute('data-theme', next);
    }
  };

  return (
    <nav className="navbar-wrap">
      <div className="navbar-bar">
        {/* Logo */}
        <Link href="/" className="navbar-logo">
          <BrandLogo size={30} />
          <span>
            IntelliShop
            <span style={{
              marginLeft: 5, fontSize: 11, fontWeight: 800,
              padding: '2px 7px', borderRadius: 6,
              background: 'linear-gradient(135deg, #4f46e5, #06b6d4)',
              color: 'white', verticalAlign: 'middle', letterSpacing: '0.4px',
            }}>AI</span>
          </span>
        </Link>

        {/* Desktop Nav links */}
        <div className="navbar-links">
          {NAV_ITEMS.map(item => {
            const active = router.pathname === item.href ||
              (item.href !== '/' && router.pathname.startsWith(item.href));
            return (
              <Link key={item.href} href={item.href} style={{
                padding: '6px 12px', borderRadius: 8,
                fontSize: 13, fontWeight: active ? 600 : 500,
                color: active ? 'var(--accent2)' : 'var(--text2)',
                background: active ? 'var(--accent-soft)' : 'transparent',
                textDecoration: 'none',
                transition: 'all 0.15s',
                letterSpacing: '-0.1px',
                whiteSpace: 'nowrap',
              }}
              onMouseEnter={e => {
                if (!active) {
                  e.currentTarget.style.color = 'var(--text)';
                  e.currentTarget.style.background = 'var(--chip-bg)';
                }
              }}
              onMouseLeave={e => {
                if (!active) {
                  e.currentTarget.style.color = 'var(--text2)';
                  e.currentTarget.style.background = 'transparent';
                }
              }}
              >
                {item.label}
              </Link>
            );
          })}
        </div>

        {/* Right side */}
        <div className="navbar-right">
          <button
            onClick={toggleTheme}
            title={theme === 'dark' ? 'Switch to Light Theme' : 'Switch to Dark Theme'}
            style={{
              display: 'inline-flex', alignItems: 'center', gap: 5,
              padding: '5px 11px', borderRadius: 20, cursor: 'pointer',
              fontSize: 12, fontWeight: 600, whiteSpace: 'nowrap',
              background: 'var(--chip-bg)', color: 'var(--text)',
              border: '1px solid var(--border2)', transition: 'all 0.15s',
            }}
          >
            {theme === 'dark' ? '☀️ Light' : '🌙 Dark'}
          </button>
          <div className="navbar-badges">
            <span style={{
              fontSize: 11, fontWeight: 600, letterSpacing: '0.4px',
              color: 'var(--green)', padding: '4px 10px', borderRadius: 20,
              border: '1px solid rgba(34,197,94,0.3)',
              background: 'var(--green-bg)', whiteSpace: 'nowrap',
            }}>
              ● Free &amp; Open
            </span>
            <span style={{
              fontSize: 11, fontWeight: 600, letterSpacing: '0.5px',
              color: 'var(--accent2)', padding: '4px 10px', borderRadius: 20,
              border: '1px solid rgba(99,102,241,0.3)',
              background: 'var(--accent-soft)', whiteSpace: 'nowrap',
            }}>
              IBM watsonx.ai
            </span>
          </div>
          <button
            type="button"
            aria-label={menuOpen ? 'Close navigation menu' : 'Open navigation menu'}
            aria-expanded={menuOpen}
            onClick={() => setMenuOpen(o => !o)}
            className="navbar-menu-btn"
          >
            {menuOpen ? '✕' : '☰'}
          </button>
        </div>
      </div>

      {/* Mobile Drawer */}
      {menuOpen && (
        <div className="navbar-mobile-drawer animate-fade">
          <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 8, marginBottom: 12 }}>
            {NAV_ITEMS.map(item => {
              const active = router.pathname === item.href ||
                (item.href !== '/' && router.pathname.startsWith(item.href));
              return (
                <Link key={item.href} href={item.href} onClick={() => setMenuOpen(false)} style={{
                  display: 'flex', alignItems: 'center', gap: 8,
                  padding: '10px 12px', borderRadius: 10,
                  fontSize: 13.5, fontWeight: active ? 700 : 500,
                  color: active ? 'var(--accent2)' : 'var(--text)',
                  background: active ? 'var(--accent-soft)' : 'var(--chip-bg)',
                  border: active ? '1px solid rgba(99,102,241,0.35)' : '1px solid var(--border)',
                  textDecoration: 'none',
                }}>
                  <span>{item.icon}</span>
                  <span>{item.label}</span>
                </Link>
              );
            })}
          </div>
          <div style={{ display: 'flex', alignItems: 'center', gap: 8, flexWrap: 'wrap' }}>
            <span style={{
              fontSize: 11, fontWeight: 600,
              color: 'var(--green)', padding: '4px 10px', borderRadius: 20,
              border: '1px solid rgba(34,197,94,0.3)',
              background: 'var(--green-bg)',
            }}>
              ● Free &amp; Open
            </span>
            <span style={{
              fontSize: 11, fontWeight: 600,
              color: 'var(--accent2)', padding: '4px 10px', borderRadius: 20,
              border: '1px solid rgba(99,102,241,0.3)',
              background: 'var(--accent-soft)',
            }}>
              IBM watsonx.ai
            </span>
          </div>
        </div>
      )}
    </nav>
  );
}

export default function App({ Component, pageProps }: AppProps) {
  useEffect(() => {
    wakeBackend(true);
    const onVisible = () => {
      if (document.visibilityState === 'visible') wakeBackend();
    };
    document.addEventListener('visibilitychange', onVisible);
    return () => document.removeEventListener('visibilitychange', onVisible);
  }, []);

  return (
    <>
      <Head>
        <title>IntelliShop AI — Intelligent Shopping Assistant</title>
        <meta name="description" content="AI-powered shopping assistant. Search, compare, analyse reviews and know exactly when to buy. Powered by IBM watsonx.ai." />
        <meta name="viewport" content="width=device-width, initial-scale=1" />
        <meta name="theme-color" content="#6366f1" />
        <link
          rel="icon"
          href="data:image/svg+xml,<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 40 40'><defs><linearGradient id='g' x1='0' y1='0' x2='1' y2='1'><stop offset='0%25' stop-color='%234f46e5'/><stop offset='100%25' stop-color='%2306b6d4'/></linearGradient></defs><rect x='2' y='2' width='36' height='36' rx='11' fill='url(%23g)'/><path d='M15 15.5V13.4C15 11 17.2 9 20 9s5 2 5 4.4v2.1' fill='none' stroke='white' stroke-width='2.2' stroke-linecap='round'/><path d='M11.6 15.5h16.8l1.2 13c.1 1.4-1 2.5-2.4 2.5H12.8c-1.4 0-2.5-1.1-2.4-2.5l1.2-13z' fill='none' stroke='white' stroke-width='2' stroke-linejoin='round'/><path d='M20 18.6l1.2 3.2 3.2 1.2-3.2 1.2-1.2 3.2-1.2-3.2-3.2-1.2 3.2-1.2z' fill='white'/></svg>"
        />
      </Head>
      <Navbar />
      <Component {...pageProps} />
    </>
  );
}
