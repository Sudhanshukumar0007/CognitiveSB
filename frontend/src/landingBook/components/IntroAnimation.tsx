import { motion, useAnimation } from 'framer-motion';
import { useEffect, useState } from 'react';

const sleep = (ms: number) => new Promise((resolve) => setTimeout(resolve, ms));

const darkTheme = {
  deskBase: '#1a0a05',
  deskGrain: '#221208',
  lamp: '#f59e0b22',
  book: '#1a1f3a',
  bookLine: 'rgba(255,255,255,0.05)',
  title: '#e8e8f0',
  subtitle: '#9999bb',
  text: '#f0e6d3',
  textStroke: '#f0e6d3',
  pencil: '#d4a843',
  eraser: '#f0c8b0',
  ring: '#c4956a',
};

const dayTheme = {
  deskBase: '#c4956a',
  deskGrain: '#d8ad7e',
  lamp: '#f59e0b11',
  book: '#f5f0e8',
  bookLine: 'rgba(26,31,58,0.05)',
  title: '#1a1f3a',
  subtitle: '#666681',
  text: '#1a1a2e',
  textStroke: '#1a1a2e',
  pencil: '#d4a843',
  eraser: '#f0c8b0',
  ring: '#7a4f2d',
};

function GhostLogo({ color = '#ffffff' }) {
  return (
    <svg width="56" height="60" viewBox="0 0 56 60" fill="none" aria-hidden="true">
      <path
        d="M9 50V25C9 13.4 17.5 6 28 6s19 7.4 19 19v25l-6.2-4.2L34.6 50 28 45.8 21.4 50l-6.2-4.2L9 50Z"
        fill={color}
        opacity="0.92"
      />
      <circle cx="21.5" cy="26.5" r="3" fill="#1a1f3a" opacity="0.75" />
      <circle cx="34.5" cy="26.5" r="3" fill="#1a1f3a" opacity="0.75" />
    </svg>
  );
}

function PenSVG() {
  return (
    <svg width="12" height="48" viewBox="0 0 12 48" fill="none" aria-hidden="true">
      <rect x="2.2" y="4" width="7.6" height="31" rx="3.8" fill="#2c2c2c" />
      <rect x="2.2" y="31" width="7.6" height="6" fill="#c9a84c" />
      <path d="M2.2 37H9.8L6 47L2.2 37Z" fill="#f0e6d3" />
      <path d="M5.25 45.2 6 47l.75-1.8" stroke="#4b3423" strokeWidth="0.75" strokeLinecap="round" />
      <rect x="3" y="0" width="6" height="7" rx="3" fill="#1f1f1f" />
      <path d="M3.4 13h5.2" stroke="#555" strokeWidth="0.8" strokeLinecap="round" opacity="0.55" />
    </svg>
  );
}

function CoffeeRing({ color }: { color: string }) {
  return (
    <svg width="92" height="70" viewBox="0 0 92 70" fill="none" aria-hidden="true">
      <ellipse cx="46" cy="35" rx="35" ry="24" stroke={color} strokeWidth="3" opacity="0.15" />
      <ellipse cx="46" cy="35" rx="27" ry="18" stroke={color} strokeWidth="1.4" opacity="0.12" />
    </svg>
  );
}

function Pencil({ color }: { color: string }) {
  return (
    <svg width="124" height="18" viewBox="0 0 124 18" fill="none" aria-hidden="true">
      <path d="M13 4h86v10H13z" fill={color} opacity="0.4" />
      <path d="M99 4 118 9l-19 5V4Z" fill="#d8b27a" opacity="0.45" />
      <path d="M116 8.2 121 9l-5 .8" stroke="#2b2116" strokeWidth="1.2" strokeLinecap="round" opacity="0.45" />
      <rect x="4" y="4" width="10" height="10" fill="#a45b6b" opacity="0.35" />
      <path d="M26 4v10M38 4v10M50 4v10" stroke="#7d5c20" strokeWidth="1" opacity="0.18" />
    </svg>
  );
}

export default function IntroAnimation({ showIntro = true, onComplete, isDarkMode }: { showIntro?: boolean; onComplete: () => void; isDarkMode?: boolean }) {
  const [prefersDark] = useState(() => {
    if (typeof isDarkMode === 'boolean') return isDarkMode;
    return true;
  });

  const theme = prefersDark ? darkTheme : dayTheme;
  const overlayCtrl = useAnimation();
  const bookCtrl = useAnimation();
  const lampCtrl = useAnimation();
  const lineCtrl = useAnimation();
  const sigCtrl = useAnimation();
  const penCtrl = useAnimation();
  const coverRightCtrl = useAnimation();
  const [written, setWritten] = useState(false);

  const deskBackground = prefersDark
    ? [
        'radial-gradient(ellipse 80% 40% at 50% 0%, #f59e0b33 0%, transparent 65%)',
        'repeating-linear-gradient(12deg, transparent, transparent 3px, #ffffff04 3px, #ffffff04 4px)',
      ].join(', ')
    : [
        'radial-gradient(ellipse 80% 40% at 50% 0%, #f59e0b11 0%, transparent 65%)',
        'repeating-linear-gradient(12deg, transparent, transparent 3px, #ffffff18 3px, #ffffff18 4px)',
      ].join(', ');

  useEffect(() => {
    if (!showIntro) return undefined;

    let cancelled = false;

    async function runSequence() {
      overlayCtrl.set({ opacity: 0 });
      bookCtrl.set({ opacity: 0, y: 20 });
      lineCtrl.set({ strokeDasharray: 760, strokeDashoffset: 760 });
      sigCtrl.set({ strokeDasharray: 150, strokeDashoffset: 150 });
      penCtrl.set({ opacity: 0, x: 42, y: 10, rotate: -28 });
      coverRightCtrl.set({ scaleX: 1 });

      await overlayCtrl.start({ opacity: 1, transition: { duration: 0.6, ease: 'easeOut' } });
      if (cancelled) return;

      lampCtrl.start({
        opacity: [0.45, 1, 0.58],
        scale: [0.98, 1.05, 1],
        transition: { duration: 0.65, ease: 'easeInOut' },
      });
      await bookCtrl.start({ opacity: 1, y: 0, transition: { duration: 0.5, ease: 'easeOut' } });
      if (cancelled) return;

      await penCtrl.start({ opacity: 1, transition: { duration: 0.2, ease: 'easeOut' } });
      if (cancelled) return;

      lineCtrl.start({ strokeDashoffset: 0, transition: { duration: 2, ease: 'linear' } });
      await penCtrl.start({
        x: [42, 100, 164, 236, 313],
        y: [10, 4, 13, 4, 12],
        transition: { duration: 2, ease: 'linear', times: [0, 0.24, 0.5, 0.78, 1] },
      });
      setWritten(true);
      if (cancelled) return;

      await sleep(300);
      if (cancelled) return;

      await penCtrl.start({
        x: 210,
        y: 65,
        rotate: -24,
        transition: { duration: 0.4, ease: 'easeInOut' },
      });
      if (cancelled) return;

      sigCtrl.start({ strokeDashoffset: 0, transition: { duration: 1, ease: 'linear' } });
      await penCtrl.start({
        x: [210, 225, 244, 261],
        y: [65, 54, 65, 72],
        transition: { duration: 1, ease: 'linear', times: [0, 0.35, 0.68, 1] },
      });
      if (cancelled) return;

      await penCtrl.start({
        y: 55,
        rotate: -9,
        opacity: 0,
        transition: { duration: 0.3, ease: 'easeIn' },
      });
      if (cancelled) return;

      await sleep(200);
      if (cancelled) return;

      await coverRightCtrl.start({
        scaleX: 0,
        transition: { duration: 0.5, ease: [0.65, 0, 0.35, 1] },
      });
      if (cancelled) return;

      if (!cancelled) {
        onComplete();
        overlayCtrl.start({ opacity: 0, transition: { duration: 0.4, ease: 'easeInOut' } });
      }
    }

    runSequence();
    return () => {
      cancelled = true;
    };
  }, [bookCtrl, coverRightCtrl, lampCtrl, lineCtrl, onComplete, overlayCtrl, penCtrl, showIntro, sigCtrl]);

  const skipIntro = () => {
    onComplete();
    overlayCtrl.start({ opacity: 0, transition: { duration: 0.25 } });
  };

  return (
    <motion.div
      animate={overlayCtrl}
      style={{
        position: 'absolute',
        inset: 0,
        zIndex: 50,
        overflow: 'hidden',
        pointerEvents: showIntro ? 'auto' : 'none',
        backgroundColor: theme.deskBase,
        backgroundImage: deskBackground,
      }}
    >
      <motion.div
        animate={lampCtrl}
        initial={{ opacity: 0.58 }}
        style={{
          position: 'absolute',
          inset: '-12% -10% 40% -10%',
          background: `radial-gradient(ellipse 45% 45% at 50% 8%, ${prefersDark ? '#f59e0b33' : '#f59e0b18'} 0%, transparent 68%)`,
          pointerEvents: 'none',
        }}
      />

      <button
        onClick={skipIntro}
        style={{
          position: 'absolute',
          top: 20,
          right: 24,
          zIndex: 60,
          background: 'transparent',
          border: '0',
          borderBottom: '1.5px dashed #f59e0b',
          color: prefersDark ? '#f0e6d3' : '#1a1a2e',
          fontFamily: 'var(--font-hand)',
          fontSize: '1.2rem',
          fontWeight: 600,
          lineHeight: 1.1,
          cursor: 'pointer',
          padding: '2px 0',
        }}
      >
        skip intro
      </button>

      <div style={{ position: 'absolute', left: '9%', top: '34%', transform: 'rotate(-30deg)' }}>
        <Pencil color={theme.pencil} />
      </div>

      <div
        style={{
          position: 'absolute',
          left: '12%',
          bottom: '15%',
          width: 46,
          height: 24,
          borderRadius: 4,
          background: theme.eraser,
          opacity: 0.3,
          transform: 'rotate(15deg)',
          boxShadow: '0 8px 18px rgba(0,0,0,0.22)',
        }}
      />

      <div style={{ position: 'absolute', right: '12%', bottom: '13%', transform: 'rotate(-8deg)' }}>
        <CoffeeRing color={theme.ring} />
      </div>

      <motion.div
        animate={bookCtrl}
        style={{
          position: 'absolute',
          left: '50%',
          top: '50%',
          width: 300,
          height: 420,
          marginLeft: -150,
          marginTop: -210,
          borderRadius: 6,
          boxShadow: '0 20px 60px #00000088, 0 -8px 40px #f59e0b33',
          perspective: 900,
        }}
      >
        <div
          style={{
            position: 'absolute',
            inset: 0,
            borderRadius: 6,
            overflow: 'hidden',
            backgroundColor: theme.book,
            backgroundImage: `repeating-linear-gradient(45deg, transparent 0 5px, ${theme.bookLine} 5px 6px)`,
            boxShadow: 'inset 0 0 20px #00000066',
            border: '0.5px solid rgba(201,168,76,0.4)',
          }}
        />

        <motion.div
          animate={coverRightCtrl}
          style={{
            position: 'absolute',
            top: 0,
            right: 0,
            width: '50%',
            height: '100%',
            transformOrigin: 'right center',
            backgroundColor: theme.book,
            backgroundImage: `repeating-linear-gradient(45deg, transparent 0 5px, ${theme.bookLine} 5px 6px)`,
            borderRadius: '0 6px 6px 0',
            boxShadow: 'inset -12px 0 18px rgba(0,0,0,0.2)',
          }}
        />

        <div
          style={{
            position: 'absolute',
            inset: 0,
            display: 'flex',
            flexDirection: 'column',
            alignItems: 'center',
            justifyContent: 'center',
            textAlign: 'center',
            padding: 32,
            filter: 'drop-shadow(0 1px 0 #ffffff22)',
          }}
        >
          <GhostLogo color={prefersDark ? '#ffffff' : '#1a1f3a'} />
          <div
            style={{
              marginTop: 18,
              fontFamily: 'var(--font-hand)',
              fontSize: 'clamp(2rem, 8vw, 3.2rem)',
              fontWeight: 700,
              color: theme.title,
            }}
          >
            ShadowByte
          </div>
          <div
            style={{
              marginTop: 4,
              fontFamily: 'var(--font-body)',
              fontStyle: 'italic',
              fontSize: 'clamp(0.9rem, 3vw, 1.05rem)',
              color: theme.subtitle,
            }}
          >
            Notes that think.
          </div>
        </div>
      </motion.div>

      <div
        style={{
          position: 'absolute',
          left: '50%',
          top: 'calc(50% - 332px)',
          width: 'min(390px, 88vw)',
          height: 150,
          transform: 'translateX(-50%)',
          pointerEvents: 'none',
        }}
      >
        <svg width="100%" height="100%" viewBox="0 0 390 150" style={{ overflow: 'visible' }}>
          <motion.text
            x="42"
            y="58"
            fill="none"
            stroke={theme.textStroke}
            strokeWidth="1.25"
            strokeLinecap="round"
            strokeLinejoin="round"
            fontFamily="var(--font-hand)"
            fontSize="52"
            fontWeight="600"
            initial={false}
            animate={lineCtrl}
            style={{
              filter: written ? 'drop-shadow(0 0 20px #f59e0b44)' : 'none',
            }}
          >
            Let us study.
          </motion.text>

          <motion.path
            d="M214 92C214 76 226 67 241 67C256 67 268 76 268 92V114L260 108L252 114L241 108L230 114L222 108L214 114V92Z"
            fill="none"
            stroke="#7c3aed"
            strokeWidth="1.5"
            strokeLinecap="round"
            strokeLinejoin="round"
            initial={false}
            animate={sigCtrl}
          />
          <motion.path
            d="M233 88h.1M250 88h.1"
            fill="none"
            stroke="#7c3aed"
            strokeWidth="4"
            strokeLinecap="round"
            initial={false}
            animate={sigCtrl}
          />
        </svg>

        <motion.div
          initial={false}
          animate={penCtrl}
          style={{
            position: 'absolute',
            top: 0,
            left: 0,
            width: 12,
            height: 48,
            transformOrigin: '6px 47px',
            filter: 'drop-shadow(0 4px 8px rgba(0,0,0,0.45))',
          }}
        >
          <PenSVG />
        </motion.div>
      </div>
    </motion.div>
  );
}
