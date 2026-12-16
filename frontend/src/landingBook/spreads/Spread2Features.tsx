export default function Spread2Features() {
  return (
    <>
      {/* LEFT PAGE */}
      <div className="page left">
        <div className="page-content">
          <h2 style={{ marginBottom: 28 }}>What's inside</h2>
          <div style={{ display: 'flex', flexDirection: 'column', gap: 28, marginTop: 12 }}>

            <div className="sticky yellow" style={{ maxWidth: 220 }}>
              <h3 style={{ fontFamily:'var(--font-hand)', marginBottom: 6 }}>🤖 AI Chat</h3>
              <p style={{ fontFamily:'var(--font-kalam)', fontSize:'0.85rem' }}>
                Talk to your documents. Ask anything, get precise answers from your own notes.
              </p>
            </div>

            <div className="sticky green" style={{ maxWidth: 230, alignSelf:'flex-end', marginRight: 12 }}>
              <h3 style={{ fontFamily:'var(--font-hand)', marginBottom: 6 }}>🧠 Recall Quiz</h3>
              <p style={{ fontFamily:'var(--font-kalam)', fontSize:'0.85rem' }}>
                AI-generated quizzes that target your weak spots. No more passive reading.
              </p>
            </div>

          </div>
        </div>
      </div>

      {/* RIGHT PAGE */}
      <div className="page right">
        <div className="page-content">
          <div style={{ display: 'flex', flexDirection: 'column', gap: 28, paddingTop: 32 }}>

            <div className="sticky pink" style={{ maxWidth: 225, marginLeft: 8 }}>
              <h3 style={{ fontFamily:'var(--font-hand)', marginBottom: 6 }}>🃏 Flashcards</h3>
              <p style={{ fontFamily:'var(--font-kalam)', fontSize:'0.85rem' }}>
                Auto-generated flashcards.
              </p>
              <p style={{ fontFamily:'var(--font-kalam)', fontSize:'0.75rem', marginTop: 6, color:'#7c3aed', fontStyle:'italic' }}>
                ↑ SM-2 spaced repetition built-in
              </p>
            </div>

            <div className="sticky blue" style={{ maxWidth: 235, alignSelf:'flex-end', marginRight: 8 }}>
              <h3 style={{ fontFamily:'var(--font-hand)', marginBottom: 6 }}>🗺️ Mind Map</h3>
              <p style={{ fontFamily:'var(--font-kalam)', fontSize:'0.85rem' }}>
                Visual knowledge graph of your entire upload.
              </p>
              {/* Tiny hand-drawn node diagram */}
              <svg viewBox="0 0 140 60" width="130" style={{ marginTop: 8 }}>
                <circle cx="20" cy="30" r="10" fill="none" stroke="#3b82f6" strokeWidth="1.5"/>
                <text x="20" y="34" textAnchor="middle" fontSize="6" fill="#1a1a2e">Main</text>
                <line x1="30" y1="25" x2="60" y2="15" stroke="#888" strokeWidth="1"/>
                <line x1="30" y1="35" x2="60" y2="45" stroke="#888" strokeWidth="1"/>
                <circle cx="68" cy="14" r="8" fill="none" stroke="#7c3aed" strokeWidth="1.2"/>
                <text x="68" y="17" textAnchor="middle" fontSize="5" fill="#1a1a2e">A</text>
                <circle cx="68" cy="46" r="8" fill="none" stroke="#22c55e" strokeWidth="1.2"/>
                <text x="68" y="49" textAnchor="middle" fontSize="5" fill="#1a1a2e">B</text>
                <line x1="76" y1="14" x2="100" y2="10" stroke="#888" strokeWidth="0.8"/>
                <circle cx="108" cy="9" r="6" fill="none" stroke="#f97316" strokeWidth="1"/>
                <text x="108" y="12" textAnchor="middle" fontSize="4" fill="#1a1a2e">a1</text>
              </svg>
            </div>

          </div>
        </div>
      </div>
    </>
  );
}
