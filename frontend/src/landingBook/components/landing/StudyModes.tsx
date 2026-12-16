const modes = [
  {
    name: 'Socratic',
    icon: '🤔',
    desc: 'AI guides you with probing questions. Never gives the answer directly. You discover it yourself.',
    color: '#7c3aed',
  },
  {
    name: 'Feynman',
    icon: '🧑‍🏫',
    desc: 'You explain the concept. AI plays the confused student — asking "why?" until the explanation is airtight.',
    color: '#2563eb',
  },
  {
    name: 'Simple',
    icon: '🧒',
    desc: 'ELI12 mode. No jargon, one analogy, plain language. For when a concept just won\'t click.',
    color: '#16a34a',
  },
  {
    name: 'Exam Prep',
    icon: '📋',
    desc: 'Core definition + common exam trap + memory hook. ≤150 words per response. High-yield recall.',
    color: '#ea580c',
  },
];

export default function StudyModes() {
  return (
    <section style={{ padding: '80px 40px', background: 'var(--bg, #faf9f6)', textAlign: 'center' }}>
      <h2 style={{ fontFamily: 'var(--font-hand, serif)', fontSize: '2rem', marginBottom: 12 }}>Study Archetypes</h2>
      <p style={{ fontFamily: 'var(--font-kalam, sans-serif)', opacity: 0.6, marginBottom: 48 }}>
        Switch modes anytime mid-session. One topic, four ways to master it.
      </p>
      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(200px, 1fr))', gap: 20, maxWidth: 880, margin: '0 auto' }}>
        {modes.map(m => (
          <div key={m.name} style={{ borderRadius: 12, padding: '28px 20px', border: `2px solid ${m.color}22`, background: `${m.color}08`, textAlign: 'left' }}>
            <div style={{ fontSize: '2rem', marginBottom: 10 }}>{m.icon}</div>
            <h3 style={{ fontFamily: 'var(--font-hand, serif)', fontSize: '1.1rem', color: m.color, marginBottom: 8 }}>{m.name}</h3>
            <p style={{ fontFamily: 'var(--font-kalam, sans-serif)', fontSize: '0.84rem', opacity: 0.75, lineHeight: 1.55 }}>{m.desc}</p>
          </div>
        ))}
      </div>
    </section>
  );
}
