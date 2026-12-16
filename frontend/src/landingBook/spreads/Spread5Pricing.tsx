export default function Spread5Pricing() {
  return (
    <>
      {/* LEFT PAGE */}
      <div className="page left">
        <div className="page-content">
          <h2 style={{ marginBottom: 24 }}>Pick your plan</h2>
          <div style={{ display:'flex', flexDirection:'column', gap:20 }}>

            <div className="index-card">
              <h3 style={{ fontFamily:'var(--font-hand)', fontSize:'1.3rem', marginBottom:6 }}>Free</h3>
              <p style={{ fontFamily:'var(--font-hand)', fontSize:'1.6rem', color:'var(--purple)', marginBottom:10 }}>
                $0 <span style={{ fontSize:'0.85rem', opacity:0.6 }}>/ forever</span>
              </p>
              <ul style={{ listStyle:'none', fontFamily:'var(--font-kalam)', fontSize:'0.85rem', lineHeight:1.8 }}>
                <li>✓ 3 uploads</li>
                <li>✓ Basic AI chat</li>
                <li>✓ 10 flashcards / session</li>
                <li style={{ opacity:0.35 }}>✗ Spaced repetition</li>
                <li style={{ opacity:0.35 }}>✗ Mind maps</li>
                <li style={{ opacity:0.35 }}>✗ All study modes</li>
              </ul>
            </div>

            <div className="index-card" style={{ borderColor:'var(--purple)', boxShadow:'0 0 0 2px rgba(124,58,237,0.2)' }}>
              <div style={{ display:'flex', alignItems:'center', gap:8, marginBottom:6 }}>
                <h3 style={{ fontFamily:'var(--font-hand)', fontSize:'1.3rem' }}>Pro</h3>
                <span style={{ fontSize:'1.1rem' }}>⭐</span>
              </div>
              <p style={{ fontFamily:'var(--font-hand)', fontSize:'1.6rem', color:'var(--purple)', marginBottom:10 }}>
                $12 <span style={{ fontSize:'0.85rem', opacity:0.6 }}>/ month</span>
              </p>
              <ul style={{ listStyle:'none', fontFamily:'var(--font-kalam)', fontSize:'0.85rem', lineHeight:1.8 }}>
                <li>✓ Unlimited uploads</li>
                <li>✓ All 4 study modes</li>
                <li>✓ SM-2 spaced repetition</li>
                <li>✓ Full mind maps</li>
                <li>✓ Priority processing</li>
              </ul>
            </div>

          </div>
        </div>
      </div>

      {/* RIGHT PAGE */}
      <div className="page right" style={{ position:'relative' }}>
        <div className="watermark">👻</div>
        <div className="page-content" style={{ display:'flex', flexDirection:'column', alignItems:'center', justifyContent:'center', textAlign:'center', height:'100%' }}>
          <h2 style={{ fontSize:'clamp(1.3rem,2.8vw,2rem)', marginBottom:10, lineHeight:1.3 }}>
            Ready to open<br/>a new chapter?
          </h2>
          <p style={{ fontFamily:'var(--font-kalam)', fontSize:'0.88rem', opacity:0.55, marginBottom:28 }}>
            Join thousands of students learning smarter.
          </p>
          <a href="/login" className="btn-primary" style={{ marginBottom:14 }}>
            Start for Free
          </a>
          <a href="/login" style={{ fontFamily:'var(--font-kalam)', fontSize:'0.85rem', color:'var(--purple)', textDecoration:'none', borderBottom:'1px dashed var(--purple)' }}>
            Already have an account? Sign in
          </a>
        </div>
        <div className="coffee-ring" />
      </div>
    </>
  );
}
