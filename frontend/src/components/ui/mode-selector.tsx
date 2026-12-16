import type { ChatMode } from '../../lib/api';

export interface ModeSelectorProps {
  mode: string;
  onChange: (mode: ChatMode) => void;
}

export function ModeSelector({ mode, onChange }: ModeSelectorProps) {
  const tabClass = (active: boolean) =>
    active
      ? 'whitespace-nowrap px-4 py-1.5 rounded-full text-sm text-purple-300 bg-purple-500/15 border border-purple-500/35 cursor-pointer'
      : 'whitespace-nowrap px-4 py-1.5 rounded-full text-sm text-white/40 border border-transparent hover:text-white/60 cursor-pointer transition-colors'

  const modes = [
    { id: 'simple', label: 'Simple', description: 'Real-world examples' },
    { id: 'technical', label: 'Technical', description: 'Advanced terminology' },
    { id: 'exam', label: 'Exam Prep', description: 'Question-answer revision' },
    { id: 'teachback', label: 'Teach Back', description: 'Explain and get feedback' },
  ] as const;

  return (
    <div className="flex flex-row gap-4 overflow-x-auto pb-2 scrollbar-hide w-full max-w-full">
      {modes.map((m) => {
        const isActive = mode === m.id;
        
        return (
          <button
            key={m.id}
            onClick={() => onChange(m.id)}
            title={m.description}
            className={tabClass(isActive)}
          >
            {m.label}
          </button>
        );
      })}
    </div>
  );
}
