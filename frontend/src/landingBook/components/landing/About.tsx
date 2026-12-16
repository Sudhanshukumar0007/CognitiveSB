export default function About() {
  return (
    <section style={{ padding: '80px 40px', background: 'var(--bg-alt, #f0ede8)', textAlign: 'center' }}>
      <div style={{ maxWidth: 680, margin: '0 auto' }}>
        <h2 style={{ fontFamily: 'var(--font-hand, serif)', fontSize: '2rem', marginBottom: 20 }}>About</h2>
        <p style={{ fontFamily: 'var(--font-kalam, sans-serif)', fontSize: '1rem', lineHeight: 1.8, opacity: 0.75, marginBottom: 24 }}>
          ShadowByte is an open-source RAG study engine built by students, for students.
          It started as a side project to fix one problem: re-reading doesn't work.
          The codebase grew to 10+ contributors and now powers active recall for learners across medicine, law, CS, and beyond.
        </p>
        <p style={{ fontFamily: 'var(--font-kalam, sans-serif)', fontSize: '0.9rem', opacity: 0.5 }}>
          Built with Flask · FAISS · LangGraph · React · Celery · Redis
        </p>
      </div>
    </section>
  );
}
