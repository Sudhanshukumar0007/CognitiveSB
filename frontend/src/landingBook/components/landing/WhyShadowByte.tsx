export default function WhyShadowByte() {
  const reasons = [
    { title: 'Built for active recall', desc: 'Every feature forces retrieval, not recognition. SM-2, Socratic mode, and graded short answers all make your brain work.' },
    { title: 'Your data, your context', desc: 'The AI only answers from your uploaded documents. No hallucinations from general knowledge.' },
    { title: 'Local-first embeddings', desc: 'Embeddings run on-device with all-MiniLM-L6-v2. Your notes never leave your session.' },
    { title: 'Open source', desc: 'Built in public with 10+ contributors. No black box, no vendor lock-in.' },
  ];

  return (
    <section style={{ padding: '80px 40px', background: 'var(--bg-alt, #f0ede8)' }}>
      <div style={{ maxWidth: 800, margin: '0 auto' }}>
        <h2 style={{ fontFamily: 'var(--font-hand, serif)', fontSize: '2rem', marginBottom: 40, textAlign: 'center' }}>
          Why ShadowByte?
        </h2>
        <div style={{ display: 'flex', flexDirection: 'column', gap: 28 }}>
          {reasons.map((r, i) => (
            <div key={i} style={{ display: 'flex', gap: 20, alignItems: 'flex-start' }}>
              <div style={{ fontFamily: 'var(--font-hand, serif)', fontSize: '1.4rem', minWidth: 32, paddingTop: 2, color: '#7c3aed' }}>
                {String(i + 1).padStart(2, '0')}
              </div>
              <div>
                <h3 style={{ fontFamily: 'var(--font-hand, serif)', fontSize: '1.1rem', marginBottom: 4 }}>{r.title}</h3>
                <p style={{ fontFamily: 'var(--font-kalam, sans-serif)', fontSize: '0.88rem', opacity: 0.7, lineHeight: 1.6 }}>{r.desc}</p>
              </div>
            </div>
          ))}
        </div>
      </div>
    </section>
  );
}
