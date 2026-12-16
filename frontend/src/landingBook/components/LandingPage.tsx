import { useCallback, useState } from 'react';
import Book from './Book';
import Features from './landing/Features';
import WhyShadowByte from './landing/WhyShadowByte';
import StudyModes from './landing/StudyModes';
import Testimonials from './landing/Testimonials';
import FAQ from './landing/FAQ';
import About from './landing/About';
import Footer from './landing/Footer';
import TornPaperEdge from './landing/TornPaperEdge';
import IntroAnimation from './IntroAnimation';
import { motion } from 'framer-motion';

export default function LandingPage({ startAtAuth }: { startAtAuth: boolean }) {
  const [showIntro, setShowIntro] = useState(!startAtAuth);
  const [night, setNight] = useState(false);
  const [targetPage, setTargetPage] = useState<number | null>(null);

  const completeIntro = useCallback(() => setShowIntro(false), []);
  const toggleNight = useCallback(() => setNight(n => !n), []);

  const handleLoginClick = (e: React.MouseEvent) => {
    e.preventDefault();
    setTargetPage(5); // Auth spread index
  };


  return (
    <div className={`landing-page ${night ? 'night' : ''}`}>
      {/* Login Button at top right */}
      {!startAtAuth && (
        <motion.div
          style={{ position: 'absolute', top: 20, right: 30, zIndex: 50, pointerEvents: showIntro ? 'none' : 'auto' }}
          initial={{ opacity: 0 }}
          animate={{ opacity: showIntro ? 0 : 1 }}
          transition={{ duration: 1 }}
        >
          <a
            href="/login"
            onClick={(e) => {
              e.preventDefault();
              handleLoginClick(e);
            }}
            className="btn-primary"
            style={{ padding: '8px 20px', fontSize: '1rem', display: 'inline-block', textDecoration: 'none' }}
          >
            Login
          </a>
        </motion.div>
      )}
      <div className="scene">
        {showIntro && (
          <IntroAnimation showIntro onComplete={completeIntro} />
        )}

        <motion.div
          className="hero-top-text"
          initial={{ opacity: 0 }}
          animate={{ opacity: showIntro ? 0 : 1 }}
          transition={{ duration: 1 }}
        >
          your AI study companion &darr;
        </motion.div>

        {/* Desk Decorations */}
        <div className="desk-item pencil">
          <svg width="24" height="150" viewBox="0 0 24 150" fill="none" xmlns="http://www.w3.org/2000/svg">
            <path d="M12 0L24 12V130L12 150L0 130V12L12 0Z" fill="var(--pencil-wood)"/>
            <path d="M0 12L12 0V150L0 130V12Z" fill="var(--pencil-shadow)"/>
            <path d="M10 140L12 150L14 140H10Z" fill="#333" opacity="0.9"/>
          </svg>
        </div>

        <div className="desk-item mug-ring"></div>
        <div className="desk-item crumpled-paper"></div>

        <motion.div
          initial={{ opacity: 0 }}
          animate={{ opacity: showIntro ? 0 : 1 }}
          transition={{ duration: 0.4 }}
          style={{
            width: '100%',
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'center',
            zIndex: 2,
            pointerEvents: showIntro ? 'none' : 'auto'
          }}
        >
          {!showIntro && <Book night={night} toggleNight={toggleNight} autoOpen={!startAtAuth} startAtAuth={startAtAuth} autoFlipTo={targetPage} onReachedTarget={() => setTargetPage(null)} />}
        </motion.div>

        <motion.div
          className="hero-bottom-text"
          initial={{ opacity: 0 }}
          animate={{ opacity: showIntro ? 0 : 1 }}
          transition={{ duration: 1, delay: 0.5 }}
        >
          scroll to explore
          <div className="scroll-arrow">&darr;</div>
        </motion.div>
      </div>

      <TornPaperEdge night={night} position="top" />
      <Features />

      <TornPaperEdge night={night} position="top" />
      <WhyShadowByte />

      <TornPaperEdge night={night} position="bottom" />
      <StudyModes />

      <TornPaperEdge night={night} position="top" />
      <Testimonials />

      <TornPaperEdge night={night} position="bottom" />
      <FAQ />

      <TornPaperEdge night={night} position="top" />
      <About />

      <Footer />
    </div>
  );
}
