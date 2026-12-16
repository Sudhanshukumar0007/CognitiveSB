export default function TornPaperEdge({ night, position = 'top' }: { night: boolean; position?: 'top' | 'bottom' }) {
  const fill = night ? '#1a1a2e' : '#faf9f6';
  const altFill = night ? '#111827' : '#f0ede8';

  const topPath = "M0,0 Q50,30 100,10 Q150,30 200,5 Q250,25 300,8 Q350,28 400,5 Q450,25 500,10 Q550,30 600,8 Q650,28 700,5 Q750,25 800,10 Q850,30 900,5 Q950,25 1000,10 Q1050,30 1100,8 Q1150,28 1200,5 L1200,0 Z";
  const bottomPath = "M0,30 Q50,0 100,20 Q150,0 200,25 Q250,5 300,22 Q350,2 400,25 Q450,5 500,20 Q550,0 600,22 Q650,2 700,20 Q750,0 800,22 Q850,2 900,20 Q950,0 1000,22 Q1050,2 1100,20 Q1150,0 1200,22 L1200,30 L0,30 Z";

  return (
    <div style={{ width: '100%', overflow: 'hidden', lineHeight: 0, transform: position === 'bottom' ? 'rotate(180deg)' : 'none' }}>
      <svg viewBox="0 0 1200 30" xmlns="http://www.w3.org/2000/svg" preserveAspectRatio="none" style={{ display: 'block', width: '100%', height: 30 }}>
        <path d={topPath} fill={altFill} />
        <path d={bottomPath} fill={fill} />
      </svg>
    </div>
  );
}
