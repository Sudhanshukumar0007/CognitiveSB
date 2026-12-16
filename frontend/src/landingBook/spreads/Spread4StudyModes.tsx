const archetypes = [
  { name:'Socratic', desc:'AI guides with questions, not answers.', color:'red' },
  { name:'Feynman', desc:'You explain it — AI pokes holes.', color:'blue' },
  { name:'Simple', desc:'ELI12 mode. Crystal clear breakdowns.', color:'green' },
  { name:'Exam Prep', desc:'High-yield recall. Question banks.', color:'orange' },
];

const chat = [
  { role:'ai', text:'You said mitosis creates two daughter cells — but what\'s the key difference from meiosis? Think about ploidy.' },
  { role:'user', text:'Oh... meiosis halves the chromosome count? So daughter cells are haploid?' },
  { role:'ai', text:'Exactly ✓ And why does that matter for sexual reproduction?' },
  { role:'user', text:'Because fertilisation restores 2n! Two haploid cells → one diploid zygote.' },
  { role:'ai', text:'Perfect. You\'ve got it. Now — when does crossing over occur?' },
];

export default function Spread4StudyModes() {
  return (
    <>
      {/* LEFT PAGE */}
      <div className="page left">
        <div className="page-content">
          <h2 style={{ marginBottom: 20 }}>Study Archetypes</h2>
          <div style={{ display:'grid', gridTemplateColumns:'1fr 1fr', gap:14 }}>
            {archetypes.map(a => (
              <div key={a.name} className={`tab-card ${a.color}`}>
                <h3 style={{ fontFamily:'var(--font-hand)', fontSize:'1.1rem', marginBottom:4 }}>{a.name}</h3>
                <p style={{ fontFamily:'var(--font-kalam)', fontSize:'0.82rem', opacity:0.8 }}>{a.desc}</p>
              </div>
            ))}
          </div>
          <p style={{ fontFamily:'var(--font-kalam)', fontSize:'0.78rem', marginTop:20, opacity:0.45, fontStyle:'italic' }}>
            Switch modes anytime mid-session →
          </p>
        </div>
      </div>

      {/* RIGHT PAGE — Socratic Chat Demo */}
      <div className="page right">
        <div className="page-content">
          <h3 style={{ fontFamily:'var(--font-hand)', marginBottom:4, fontSize:'1.1rem' }}>Socratic mode — live demo</h3>
          <p style={{ fontFamily:'var(--font-kalam)', fontSize:'0.75rem', opacity:0.45, marginBottom:16 }}>
            Topic: Cell Division
          </p>
          <div style={{ display:'flex', flexDirection:'column', gap:0 }}>
            {chat.map((c, i) => (
              <div key={i} className={`chat-line ${c.role === 'ai' ? 'ai' : 'user'}`}>
                <span className="chat-speaker">{c.role === 'ai' ? '👻 ShadowByte' : '✏️ You'}</span>
                <div className="bubble">{c.text}</div>
              </div>
            ))}
          </div>
        </div>
      </div>
    </>
  );
}
