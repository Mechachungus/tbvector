import { HOW_TO_USE_CONTENT, HowToStep } from '../content';

/* Simple pictogram illustrations for each step. Decorative: the step text carries the meaning. */

function Floor() {
  return <line className="hs-floor" x1="8" y1="138" x2="232" y2="138" />;
}

/** Glass partition with the TBVector unit mounted at face height, display facing left. */
function MountedDevice({ led = 'idle' }: { led?: 'idle' | 'listening' }) {
  return (
    <g>
      <rect className="hs-glass" x="200" y="16" width="6" height="122" rx="1.5" />
      <rect className="hs-device" x="178" y="54" width="22" height="32" rx="6" />
      <rect className="hs-display" x="182" y="60" width="12" height="13" rx="2" />
      <circle className={led === 'listening' ? 'hs-led-listen' : 'hs-led-ok'} cx="188" cy="79" r="2.6" />
    </g>
  );
}

function Person({ x, role }: { x: number; role: 'pro' | 'patient' }) {
  const cls = role === 'pro' ? 'hs-pro' : 'hs-patient';
  return (
    <g className={cls}>
      <circle cx={x} cy="62" r="9" />
      <rect x={x - 13} y="74" width="26" height="38" rx="11" />
      <rect x={x - 10} y="106" width="8" height="32" rx="3" />
      <rect x={x + 2} y="106" width="8" height="32" rx="3" />
      {role === 'pro' && (
        <path className="hs-cross" d={`M${x - 4} 90h8M${x} 86v8`} />
      )}
    </g>
  );
}

function InstructIllustration() {
  return (
    <svg viewBox="0 0 240 150" className="howto-svg" aria-hidden="true">
      <Floor />
      <MountedDevice />
      <Person x={84} role="pro" />
      <Person x={146} role="patient" />
      {/* Speech bubble from the professional */}
      <path
        className="hs-bubble"
        d="M60 18h52a8 8 0 0 1 8 8v12a8 8 0 0 1-8 8H82l-8 7v-7H60a8 8 0 0 1-8-8V26a8 8 0 0 1 8-8z"
      />
      <circle className="hs-bubble-dot" cx="74" cy="32" r="2.4" />
      <circle className="hs-bubble-dot" cx="86" cy="32" r="2.4" />
      <circle className="hs-bubble-dot" cx="98" cy="32" r="2.4" />
    </svg>
  );
}

function CoughIllustration() {
  return (
    <svg viewBox="0 0 240 150" className="howto-svg" aria-hidden="true">
      <Floor />
      <MountedDevice led="listening" />
      <Person x={34} role="pro" />
      <Person x={146} role="patient" />

      {/* Step-back arrow under the professional */}
      <path className="hs-move" d="M76 146H50m6-4-6 4 6 4" />

      {/* ~1 m distance marker between professional and device */}
      <path className="hs-guide" d="M34 26v24M178 26v26" />
      <path className="hs-dim" d="M34 32H178M40 28l-6 4 6 4M172 28l6 4-6 4" />
      <rect className="hs-dim-label-bg" x="84" y="23" width="44" height="18" rx="9" />
      <text className="hs-dim-label" x="106" y="35.5" textAnchor="middle">
        ≈ 1 m
      </text>

      {/* Cough waves travelling toward the device */}
      <path className="hs-cough" d="M160 56q4 6 0 12M167 52q6 10 0 20M174 49q7 13 0 26" />
    </svg>
  );
}

function ResultIllustration() {
  return (
    <svg viewBox="0 0 240 150" className="howto-svg" aria-hidden="true">
      <rect className="hs-glass" x="196" y="10" width="7" height="128" rx="1.5" />
      <rect className="hs-device" x="136" y="28" width="60" height="94" rx="14" />
      <rect className="hs-display" x="146" y="40" width="40" height="44" rx="5" />
      {/* Cough waveform being analysed on the display */}
      <path
        className="hs-wave"
        d="M150 62h6l3-9 4 18 4-24 4 28 3-13h8"
      />
      <circle className="hs-led-ok" cx="158" cy="104" r="5" />
      <circle className="hs-led-alert" cx="174" cy="104" r="5" />

      {/* Two possible outcomes */}
      <g>
        <rect className="hs-chip hs-chip-ok" x="8" y="36" width="122" height="28" rx="14" />
        <circle className="hs-led-ok" cx="23" cy="50" r="5" />
        <text className="hs-chip-text" x="34" y="54">
          No signs of TB
        </text>
      </g>
      <g>
        <rect className="hs-chip hs-chip-alert" x="8" y="78" width="122" height="28" rx="14" />
        <circle className="hs-led-alert" cx="23" cy="92" r="5" />
        <text className="hs-chip-text" x="34" y="96">
          Possible TB
        </text>
      </g>
    </svg>
  );
}

function StepIllustration({ id }: { id: HowToStep['id'] }) {
  switch (id) {
    case 'instruct':
      return <InstructIllustration />;
    case 'cough':
      return <CoughIllustration />;
    default:
      return <ResultIllustration />;
  }
}

export function HowToUseSection() {
  const c = HOW_TO_USE_CONTENT;
  return (
    <section id="how-to-use" className="section-pad howto-section">
      <div className="container">
        <div className="section-header-row">
          <div>
            <p className="eyebrow">{c.eyebrow}</p>
            <h2 className="section-title">{c.title}</h2>
            <p className="section-subtitle howto-subtitle">{c.subtitle}</p>
          </div>
          <span className="concept-badge">{c.badge}</span>
        </div>

        <ol className="howto-grid">
          {c.steps.map((s) => (
            <li key={s.id} className="howto-card">
              <div className="howto-visual">
                <StepIllustration id={s.id} />
              </div>
              <div className="howto-body">
                <div className="howto-meta">
                  <span className="flow-num">{s.step}</span>
                  <span className="mini-label howto-actor">{s.actor}</span>
                </div>
                <h3>{s.title}</h3>
                <p>{s.detail}</p>
              </div>
            </li>
          ))}
        </ol>

        <p className="howto-note">
          <span className="howto-note-icon" aria-hidden="true">i</span>
          {c.note}
        </p>
      </div>
    </section>
  );
}
