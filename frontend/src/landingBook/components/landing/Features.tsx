export default function Features() {
  const features = [
    { icon: '🤖', title: 'AI Chat', desc: 'Talk to your documents. Ask anything, get precise answers grounded in your own notes.' },
    { icon: '🧠', title: 'Recall Quiz', desc: 'AI-generated MCQs that target your weak spots. No more passive reading.' },
    { icon: '🃏', title: 'Flashcards', desc: 'Auto-generated flashcards with SM-2 spaced repetition built in.' },
    { icon: '🗺️', title: 'Mind Map', desc: 'Visual knowledge graph of your entire upload — see how ideas connect.' },
    { icon: '📝', title: 'Smart Notes', desc: 'Key concepts extracted and ranked by exam importance.' },
    { icon: '🎭', title: 'Study Modes', desc: 'Socratic, Feynman, Simple, and Exam Prep — switch anytime mid-session.' },
  ];

  return (
    <section style={{ padding: '80px 40px', background: 'var(--bg, #faf9f6)', textAlign: 'center' }}>
      <h2 style={{ fontFamily: 'var(--font-hand, serif)', fontSize: '2.2rem', marginBottom: 12 }}>What's inside</h2>
      <p style={{ fontFamily: 'var(--font-kalam, sans-serif)', opacity: 0.6, marginBottom: 48 }}>
        Everything you need to go from upload to mastery.
      </p>
      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(240px, 1fr))', gap: 24, maxWidth: 900, margin: '0 auto' }}>
        {features.map(f => (
          <div key={f.title} style={{ background: '#fff', borderRadius: 12, padding: '24px 20px', boxShadow: '0 2px 12px rgba(0,0,0,0.07)', textAlign: 'left' }}>
            <div style={{ fontSize: '1.8rem', marginBottom: 10 }}>{f.icon}</div>
            <h3 style={{ fontFamily: 'var(--font-hand, serif)', fontSize: '1.1rem', marginBottom: 6 }}>{f.title}</h3>
            <p style={{ fontFamily: 'var(--font-kalam, sans-serif)', fontSize: '0.85rem', opacity: 0.7, lineHeight: 1.5 }}>{f.desc}</p>
          </div>
        ))}
      </div>
    </section>
  );
}
