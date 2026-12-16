export default function Spread0ClosedCover() {
  return (
    <>
      {/* Invisible left side */}
      <div style={{ width: '50%', height: '100%', background: 'transparent' }}></div>

      {/* Right side - The actual cover */}
      <div style={{
        width: '50%',
        height: '100%',
        background: 'var(--book-cover, #1a1a1a)',
        color: '#f0f0f0',
        display: 'flex',
        flexDirection: 'column',
        alignItems: 'center',
        justifyContent: 'center',
        borderLeft: '4px solid #000',
        boxShadow: 'inset 4px 0 10px rgba(0,0,0,0.5)',
        borderRadius: '0 4px 4px 0',
        position: 'relative',
        zIndex: 2
      }}>
        <div style={{
          border: '2px solid rgba(255,255,255,0.15)',
          padding: '40px',
          borderRadius: '8px',
          textAlign: 'center',
          backdropFilter: 'blur(2px)'
        }}>
          <span className="ghost-icon" style={{ fontSize: '4rem', filter: 'brightness(0) invert(1)' }}>👻</span>
          <h1 style={{
            fontFamily: 'var(--font-hand)',
            fontSize: '3rem',
            margin: '20px 0 10px',
            letterSpacing: '2px',
            color: '#fff'
          }}>ShadowByte</h1>
          <p style={{
            fontFamily: 'var(--font-body)',
            opacity: 0.7,
            fontStyle: 'italic',
            color: '#ccc'
          }}>Notes that think.</p>
        </div>
      </div>
    </>
  );
}
