import { Check } from 'lucide-react';

// Compact 4-stage journey mapped cleanly onto the 6 underlying workflow states
const STAGES = [
  { stage: 1, label: 'Upload Invoice', targetStep: 1, matches: [1] },
  { stage: 2, label: 'Verify Details', targetStep: 2, matches: [2, 3] },
  { stage: 3, label: 'Analyse Warranty', targetStep: 4, matches: [4] },
  { stage: 4, label: 'Generate Claim', targetStep: 5, matches: [5, 6] },
];

export function WorkflowStepper({ currentStep, maxReachableStep, onStepClick }) {
  const activeStageObj = STAGES.find((s) => s.matches.includes(currentStep)) || STAGES[0];
  const activeStage = activeStageObj.stage;
  const subLabel =
    currentStep === 2 ? 'Verify Product Details' :
    currentStep === 3 ? 'Confirm Issue & Analyse' :
    currentStep === 5 ? 'Review Assessment' :
    currentStep === 6 ? 'Claim Report & Email' :
    activeStageObj.label;

  return (
    <div className="stack-sm" style={{ gap: 8 }}>
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', fontSize: '0.84rem', color: 'var(--text-secondary)', fontVariantNumeric: 'tabular-nums' }}>
        <span>
          <strong style={{ color: 'var(--text)' }}>Step {activeStage} of {STAGES.length}</strong> — {subLabel}
        </span>
        <span>{Math.round(((activeStage - 1) / (STAGES.length - 1)) * 100)}% progress</span>
      </div>

      <nav
        className="stepper"
        aria-label="Claim workflow progress"
        style={{ gridTemplateColumns: 'repeat(4, minmax(0, 1fr))', marginBottom: 0 }}
      >
        {STAGES.map((s) => {
          const isActive = s.stage === activeStage;
          const isCompleted = s.stage < activeStage;
          const canClick =
            s.stage !== 3 &&
            s.targetStep <= maxReachableStep &&
            !isActive;

          const classes = [
            'stepper-item',
            isActive ? 'active' : '',
            isCompleted ? 'completed' : '',
            canClick ? 'clickable' : '',
          ]
            .filter(Boolean)
            .join(' ');

          return (
            <button
              key={s.stage}
              type="button"
              className={classes}
              disabled={!canClick}
              onClick={() => canClick && onStepClick(s.targetStep)}
              aria-current={isActive ? 'step' : undefined}
            >
              <span className="stepper-dot" aria-hidden="true">
                {isCompleted ? <Check size={13} strokeWidth={2.6} /> : s.stage}
              </span>
              <span className="stepper-label">{s.label}</span>
            </button>
          );
        })}
      </nav>
    </div>
  );
}
