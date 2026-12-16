export default function Footer() {
  return (
    <footer style={{ padding: '32px 40px', background: '#1a1a2e', color: '#fff', textAlign: 'center' }}>
      <div style={{ maxWidth: 800, margin: '0 auto', display: 'flex', flexDirection: 'column', gap: 12, alignItems: 'center' }}>
        <div style={{ fontFamily: 'var(--font-hand, serif)', fontSize: '1.2rem', opacity: 0.9 }}>
          ShadowByte
        </div>
        <p style={{ fontFamily: 'var(--font-kalam, sans-serif)', fontSize: '0.8rem', opacity: 0.4 }}>
          Open source · Built for active recall · MIT License
        </p>
        <div style={{ display: 'flex', gap: 24, fontFamily: 'var(--font-kalam, sans-serif)', fontSize: '0.85rem', opacity: 0.6 }}>
          <a href="/privacy" style={{ color: '#fff' }}>Privacy and data use</a>
          <a href="/login" style={{ color: '#fff', textDecoration: 'none' }}>Login</a>
        </div>
        <p style={{ fontFamily: 'var(--font-kalam, sans-serif)', fontSize: '0.75rem', opacity: 0.3, marginTop: 8 }}>
          © {new Date().getFullYear()} ShadowByte. All rights reserved.
        </p>
      </div>
    </footer>
  );
}
