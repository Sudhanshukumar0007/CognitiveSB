import { useState } from 'react';

const faqs = [
  { q: 'What file types can I upload?', a: 'PDF, DOCX, TXT, and PPTX. The upload limit depends on the server. You can also paste a YouTube URL and ShadowByte will pull the transcript.' },
  { q: 'Does my data leave my device?', a: 'Yes. The server stores extracted text and study history. Groq or Amazon Bedrock processes content for AI features. See Privacy and data use for details.' },
  { q: 'How does spaced repetition work?', a: 'We use the SM-2 algorithm. Rate each flashcard 0–5 after reviewing. High ratings push the card further into the future; low ratings reset it to tomorrow.' },
  { q: 'Can I use it for YouTube lectures?', a: 'Public videos with accessible transcripts may work. Some hosts block transcript requests. ShadowByte chunks and embeds the transcript the same way it handles documents.' },
  { q: 'Is it free?', a: 'ShadowByte is open source. Hosting and AI providers may charge for usage.' },
];

export default function FAQ() {
  const [open, setOpen] = useState<number | null>(null);

  return (
    <section style={{ padding: '80px 40px', background: 'var(--bg, #faf9f6)' }}>
      <div style={{ maxWidth: 700, margin: '0 auto' }}>
        <h2 style={{ fontFamily: 'var(--font-hand, serif)', fontSize: '2rem', marginBottom: 40, textAlign: 'center' }}>
          Frequently asked
        </h2>
        <div style={{ display: 'flex', flexDirection: 'column', gap: 12 }}>
          {faqs.map((faq, i) => (
            <div key={i} style={{ borderRadius: 10, border: '1px solid #e5e7eb', overflow: 'hidden' }}>
              <button
                onClick={() => setOpen(open === i ? null : i)}
                style={{ width: '100%', textAlign: 'left', padding: '16px 20px', background: 'none', border: 'none', cursor: 'pointer', display: 'flex', justifyContent: 'space-between', alignItems: 'center', fontFamily: 'var(--font-hand, serif)', fontSize: '1rem' }}
              >
                {faq.q}
                <span style={{ fontSize: '1.2rem', transition: 'transform 0.2s', transform: open === i ? 'rotate(45deg)' : 'none' }}>+</span>
              </button>
              {open === i && (
                <div style={{ padding: '0 20px 16px', fontFamily: 'var(--font-kalam, sans-serif)', fontSize: '0.88rem', opacity: 0.75, lineHeight: 1.6 }}>
                  {faq.a}
                </div>
              )}
            </div>
          ))}
        </div>
      </div>
    </section>
  );
}
