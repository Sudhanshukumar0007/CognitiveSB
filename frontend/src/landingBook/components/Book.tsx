import { useState, useRef, useCallback, useEffect } from 'react';
import Spread0ClosedCover from '../spreads/Spread0ClosedCover';
import Spread1Cover from '../spreads/Spread1Cover';
import Spread2Features from '../spreads/Spread2Features';
import Spread4StudyModes from '../spreads/Spread4StudyModes';
import Spread5Pricing from '../spreads/Spread5Pricing';
import Spread6Auth from '../spreads/Spread6Auth';

const TOTAL = 6;

type Direction = 'forward' | 'backward'
interface BookProps {
  night: boolean
  toggleNight: () => void
  autoOpen: boolean
  startAtAuth: boolean
  autoFlipTo: number | null
  onReachedTarget: () => void
}

function SpreadHalf({ spread, side }: { spread: React.ReactNode; side: 'left' | 'right' }) {
  return (
    <div style={{
      position: 'absolute',
      top: 0,
      left: 0,
      width: '100%',
      height: '100%',
      overflow: 'hidden',
      background: 'var(--page-light)'
    }}>
      <div style={{
        position: 'absolute',
        top: 0,
        left: side === 'left' ? 0 : '-100%',
        width: '200%',
        height: '100%'
      }}>
        {spread}
      </div>
    </div>
  );
}

export default function Book({ night, toggleNight, autoOpen, startAtAuth, autoFlipTo, onReachedTarget }: BookProps) {
  const [current, setCurrent] = useState(() => (startAtAuth ? TOTAL - 1 : (autoOpen ? 1 : 0)));
  const [flipping, setFlipping] = useState(false);
  const [flipDir, setFlipDir]   = useState<Direction | null>(null);
  const [animating, setAnimating] = useState(false);

  const dragStart = useRef<number | null>(null);

  const spreads = [
    <Spread0ClosedCover key="cover" />,
    <Spread1Cover night={night} toggleNight={toggleNight} key="spread1" />,
    <Spread2Features key="spread2" />,
    <Spread4StudyModes key="spread4" />,
    <Spread5Pricing key="spread5" />,
    <Spread6Auth key="spread6" />,
  ];

  const flipTo = useCallback((dir: Direction) => {
    if (animating) return;
    if (dir === 'forward' && current >= TOTAL - 1) return;
    if (dir === 'backward' && current <= 0) return;

    setFlipDir(dir);
    setFlipping(true);
    setAnimating(true);

    setTimeout(() => {
      setCurrent(prev => dir === 'forward' ? prev + 1 : prev - 1);
      setFlipping(false);
      setFlipDir(null);
      setAnimating(false);
    }, 700);
  }, [animating, current]);

  useEffect(() => {
    if (autoFlipTo !== undefined && autoFlipTo !== null) {
      if (current < autoFlipTo && !animating && !flipping) {
        // slightly delayed flip to allow render cycles to settle, making it look natural
        const t = setTimeout(() => flipTo('forward'), 50);
        return () => clearTimeout(t);
      } else if (current > autoFlipTo && !animating && !flipping) {
        const t = setTimeout(() => flipTo('backward'), 50);
        return () => clearTimeout(t);
      } else if (current === autoFlipTo && !animating && !flipping) {
        if (onReachedTarget) onReachedTarget();
      }
    }
  }, [autoFlipTo, current, animating, flipping, flipTo, onReachedTarget]);

  const handlePointerDown = (e: React.PointerEvent) => {
    dragStart.current = e.clientX;
  };
  const handlePointerUp = (e: React.PointerEvent) => {
    if (dragStart.current === null) return;
    const delta = e.clientX - dragStart.current;
    if (Math.abs(delta) > 50) {
      flipTo(delta < 0 ? 'forward' : 'backward');
    }
    dragStart.current = null;
  };

  const handleKey = useCallback((e: React.KeyboardEvent) => {
    if (e.target instanceof HTMLInputElement) return;
    if (e.key === 'ArrowRight') flipTo('forward');
    if (e.key === 'ArrowLeft')  flipTo('backward');
  }, [flipTo]);

  return (
    <>
      <div
        className="book"
        onPointerDown={handlePointerDown}
        onPointerUp={handlePointerUp}
        onKeyDown={handleKey}
        tabIndex={0}
        style={{ outline:'none', position: 'relative' }}
      >
        {!flipping ? (
          <div
            key={current}
            style={{ display:'flex', width:'100%', height:'100%', position:'relative' }}
          >
            {spreads[current]}
          </div>
        ) : (
          <>
            <div style={{ position: 'absolute', left: 0, top: 0, width: '50%', height: '100%' }}>
              <SpreadHalf spread={spreads[flipDir === 'forward' ? current : current - 1]} side="left" />
            </div>
            <div style={{ position: 'absolute', right: 0, top: 0, width: '50%', height: '100%' }}>
              <SpreadHalf spread={spreads[flipDir === 'forward' ? current + 1 : current]} side="right" />
            </div>
            <div
              style={{
                position:'absolute',
                top:0, left: flipDir === 'forward' ? '50%' : 0,
                width:'50%', height:'100%',
                transformOrigin: flipDir === 'forward' ? 'left center' : 'right center',
                transformStyle:'preserve-3d',
                animation: flipDir === 'forward'
                  ? 'flipForward 0.7s cubic-bezier(0.645,0.045,0.355,1) forwards'
                  : 'flipBackward 0.7s cubic-bezier(0.645,0.045,0.355,1) forwards',
                zIndex: 20,
                pointerEvents:'none',
              }}
            >
              <div style={{
                position:'absolute', inset:0,
                backfaceVisibility:'hidden',
                WebkitBackfaceVisibility:'hidden',
                boxShadow: flipDir==='forward' ? '-6px 0 20px rgba(0,0,0,0.25)' : '6px 0 20px rgba(0,0,0,0.25)',
              }}>
                <SpreadHalf spread={spreads[current]} side={flipDir === 'forward' ? 'right' : 'left'} />
              </div>
              <div style={{
                position:'absolute', inset:0,
                transform:'rotateY(180deg)',
                backfaceVisibility:'hidden',
                WebkitBackfaceVisibility:'hidden',
                boxShadow: flipDir==='forward' ? '6px 0 20px rgba(0,0,0,0.2)' : '-6px 0 20px rgba(0,0,0,0.2)',
              }}>
                <SpreadHalf spread={spreads[flipDir === 'forward' ? current + 1 : current - 1]} side={flipDir === 'forward' ? 'left' : 'right'} />
                <div style={{ position: 'absolute', inset: 0, background: 'rgba(0,0,0,0.05)', pointerEvents: 'none' }} />
              </div>
            </div>
          </>
        )}
      </div>

      <button
        className="nav-arrow prev"
        onClick={() => flipTo('backward')}
        disabled={current === 0}
        aria-label="Previous spread"
      >◀</button>
      <button
        className="nav-arrow next"
        onClick={() => flipTo('forward')}
        disabled={current === TOTAL - 1}
        aria-label="Next spread"
      >▶</button>

      <div className="page-number">
        pg. {String(current + 1).padStart(2,'0')} / {String(TOTAL).padStart(2,'0')}
      </div>

      <style>{`
        @keyframes flipForward {
          0%   { transform: rotateY(0deg); }
          100% { transform: rotateY(-180deg); }
        }
        @keyframes flipBackward {
          0%   { transform: rotateY(0deg); }
          100% { transform: rotateY(180deg); }
        }
      `}</style>
    </>
  );
}
