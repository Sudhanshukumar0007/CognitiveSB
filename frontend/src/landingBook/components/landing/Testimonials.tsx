const testimonials = [
  { name: 'Aryan K.', role: 'Med student', quote: 'Uploaded a 200-page pharmacology PDF. ShadowByte had me quizzing myself in under a minute. SM-2 spacing actually works.' },
  { name: 'Priya S.', role: 'CS undergrad', quote: 'Socratic mode is genuinely annoying in the best way. It refuses to just tell me the answer. My exam scores went up.' },
  { name: 'Jake T.', role: 'Law student', quote: 'I paste case law, ask questions, and get answers cited directly from the document. No hallucinations, no guessing.' },
];

export default function Testimonials() {
  return (
    <section style={{ padding: '80px 40px', background: 'var(--bg-alt, #f0ede8)', textAlign: 'center' }}>
      <h2 style={{ fontFamily: 'var(--font-hand, serif)', fontSize: '2rem', marginBottom: 48 }}>What students say</h2>
      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(260px, 1fr))', gap: 24, maxWidth: 900, margin: '0 auto' }}>
        {testimonials.map((t, i) => (
          <div key={i} style={{ background: '#fff', borderRadius: 12, padding: '28px 24px', boxShadow: '0 2px 12px rgba(0,0,0,0.06)', textAlign: 'left' }}>
            <p style={{ fontFamily: 'var(--font-kalam, sans-serif)', fontSize: '0.9rem', lineHeight: 1.6, opacity: 0.8, marginBottom: 20 }}>
              "{t.quote}"
            </p>
            <div>
              <div style={{ fontFamily: 'var(--font-hand, serif)', fontWeight: 600 }}>{t.name}</div>
              <div style={{ fontFamily: 'var(--font-kalam, sans-serif)', fontSize: '0.8rem', opacity: 0.5 }}>{t.role}</div>
            </div>
          </div>
        ))}
      </div>
    </section>
  );
}
