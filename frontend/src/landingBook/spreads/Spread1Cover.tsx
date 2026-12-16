export default function Spread1Cover({ night, toggleNight }: { night: boolean; toggleNight: () => void }) {
  return (
    <>
      {/* LEFT PAGE */}
      <div className="page left">
        <div className="page-content" style={{ display: 'flex', flexDirection: 'column', alignItems: 'center', justifyContent: 'center', textAlign: 'center' }}>
          <span className="ghost-icon">👻</span>
          <div className="ghost-logo">ShadowByte</div>
          <p style={{ fontFamily: 'var(--font-hand)', fontSize: 'clamp(1rem,1.8vw,1.3rem)', marginTop: 10, color: 'var(--ink)', opacity: 0.75 }}>
            Where your notes come alive.
          </p>
          <p style={{ fontFamily: 'var(--font-body)', fontSize: '0.85rem', marginTop: 6, opacity: 0.5, color: 'var(--ink)' }}>
            Upload anything. Learn everything.
          </p>
        </div>
      </div>

      {/* RIGHT PAGE */}
      <div className="page right" style={{ position: 'relative' }}>
        <button className="night-toggle" onClick={toggleNight}>
          {night ? '☀️ Day' : '🌙 Night'}
        </button>
        {/* Aged doodles */}
        <svg className="doodle-faint" width="100%" height="100%" viewBox="0 0 400 500" style={{ top: 0, left: 0 }}>
          {/* Brain doodle */}
          <ellipse cx="80" cy="90" rx="28" ry="20" stroke="#888" strokeWidth="1.5" fill="none" />
          <path d="M60 90 Q65 75 75 85 Q85 70 95 82 Q105 70 108 88" stroke="#888" strokeWidth="1.2" fill="none" />
          {/* Lightbulb */}
          <circle cx="330" cy="120" r="18" stroke="#888" strokeWidth="1.5" fill="none" />
          <path d="M322 138 L338 138 M325 144 L335 144" stroke="#888" strokeWidth="1.2" />
          <line x1="330" y1="102" x2="330" y2="96" stroke="#888" strokeWidth="1.2" />
          <line x1="316" y1="108" x2="311" y2="103" stroke="#888" strokeWidth="1.2" />
          <line x1="344" y1="108" x2="349" y2="103" stroke="#888" strokeWidth="1.2" />
          {/* Arrows */}
          <path d="M150 200 Q200 180 250 200" stroke="#888" strokeWidth="1.5" fill="none" markerEnd="url(#arr)" />
          <path d="M100 300 Q150 320 200 300 Q250 280 300 310" stroke="#888" strokeWidth="1.3" fill="none" />
          {/* Star doodles */}
          <text x="60" y="250" fontSize="16" fill="#888" opacity="0.5">✦</text>
          <text x="320" y="350" fontSize="12" fill="#888" opacity="0.4">✦</text>
          <text x="200" y="420" fontSize="10" fill="#888" opacity="0.3">✦</text>
          {/* Notes margin */}
          <text x="30" y="380" fontSize="9" fill="#888" opacity="0.4" fontStyle="italic">remember to study!</text>
          <text x="280" y="200" fontSize="9" fill="#888" opacity="0.3" fontStyle="italic">big test tmrw</text>
        </svg>
        <div className="page-content" style={{ display: 'flex', flexDirection: 'column', justifyContent: 'flex-end', height: '100%', paddingBottom: 48, paddingRight: 32 }}>
          <div style={{ marginBottom: 12, position: 'relative', display: 'inline-block' }}>
            <p style={{ fontFamily: 'var(--font-hand)', fontSize: '1.4rem', color: 'var(--ink)', transform: 'rotate(-5deg)', opacity: 0.85 }}>
              turn the pages and explore ShadowByte
            </p>
            {/* Hand-drawn arrow pointing left */}
            <svg width="60" height="40" viewBox="0 0 60 40" fill="none" style={{ position: 'absolute', right: -30, bottom: -10, transform: 'rotate(10deg)', opacity: 0.7 }}>
              <path d="M50 20 Q30 5 10 20" stroke="var(--ink)" strokeWidth="2" fill="none" strokeLinecap="round" />
              <path d="M10 20 L20 10 M10 20 L20 30" stroke="var(--ink)" strokeWidth="2" fill="none" strokeLinecap="round" strokeLinejoin="round" />
            </svg>
          </div>
        </div>
      </div>
    </>
  );
}
