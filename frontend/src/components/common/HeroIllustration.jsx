export function HeroIllustration() {
  return (
    <svg
      viewBox="0 0 420 290"
      fill="none"
      xmlns="http://www.w3.org/2000/svg"
      role="img"
      aria-label="Illustration showing an invoice document flowing through policy verification into a protected warranty claim shield"
      style={{ width: '100%', maxWidth: 420, height: 'auto' }}
    >
      {/* Subtle lime glow */}
      <circle cx="305" cy="145" r="105" fill="#C5F467" fillOpacity="0.08" />

      {/* Connecting path */}
      <path
        d="M148 145C178 145 186 112 214 112C236 112 246 145 272 145"
        stroke="#C5F467"
        strokeWidth="2"
        strokeDasharray="5 5"
        strokeLinecap="round"
      />
      <circle cx="148" cy="145" r="4" fill="#C5F467" />
      <circle cx="272" cy="145" r="4" fill="#C5F467" />

      {/* Left card: Invoice document */}
      <rect x="24" y="54" width="124" height="176" rx="16" fill="#1F241C" stroke="#363E31" strokeWidth="1.5" />
      <rect x="42" y="74" width="54" height="8" rx="4" fill="#C5F467" />
      <rect x="42" y="96" width="88" height="6" rx="3" fill="#4B5546" />
      <rect x="42" y="110" width="72" height="6" rx="3" fill="#3B4337" />
      <line x1="42" y1="132" x2="130" y2="132" stroke="#32392E" strokeWidth="1" />
      <rect x="42" y="146" width="60" height="6" rx="3" fill="#4B5546" />
      <rect x="108" y="146" width="22" height="6" rx="3" fill="#C5F467" fillOpacity="0.7" />
      <rect x="42" y="162" width="48" height="6" rx="3" fill="#3B4337" />
      <rect x="104" y="162" width="26" height="6" rx="3" fill="#4B5546" />
      <rect x="42" y="190" width="88" height="22" rx="7" fill="#2A3026" stroke="#3D4638" />
      <text x="53" y="205" fill="#C5D0BE" fontSize="9.5" fontFamily="Inter, sans-serif" fontWeight="600">
        INVOICE PDF
      </text>

      {/* Center pill: Policy Check */}
      <rect x="172" y="78" width="84" height="44" rx="12" fill="#262C22" stroke="#C5F467" strokeOpacity="0.45" />
      <circle cx="192" cy="100" r="8" fill="#C5F467" fillOpacity="0.18" />
      <path d="M189 100L191.2 102.2L195.5 97.6" stroke="#C5F467" strokeWidth="1.6" strokeLinecap="round" strokeLinejoin="round" />
      <text x="206" y="97" fill="#F6F7F3" fontSize="8.5" fontFamily="Inter, sans-serif" fontWeight="700">
        INDIA
      </text>
      <text x="206" y="108" fill="#A9B0A4" fontSize="8" fontFamily="Inter, sans-serif">
        POLICY
      </text>

      {/* Bottom mini tag: Date Math */}
      <rect x="170" y="166" width="88" height="40" rx="12" fill="#1F241C" stroke="#363E31" />
      <text x="184" y="183" fill="#C5F467" fontSize="8" fontFamily="Inter, sans-serif" fontWeight="700">
        EVIDENCE
      </text>
      <text x="184" y="196" fill="#C5D0BE" fontSize="8.5" fontFamily="Inter, sans-serif">
        TRACEABLE
      </text>

      {/* Right card: Warranty Shield */}
      <rect x="272" y="48" width="124" height="190" rx="18" fill="#22271F" stroke="#46513E" strokeWidth="1.5" />
      <path
        d="M334 76L368 89.5V117C368 139.2 353.3 156 334 163C314.7 156 300 139.2 300 117V89.5L334 76Z"
        fill="#C5F467"
      />
      <path
        d="M320.5 119.5L329.8 128.8L348 109.5"
        stroke="#111310"
        strokeWidth="4.5"
        strokeLinecap="round"
        strokeLinejoin="round"
      />
      <rect x="294" y="182" width="80" height="8" rx="4" fill="#F6F7F3" fillOpacity="0.88" />
      <rect x="304" y="198" width="60" height="6" rx="3" fill="#8B9485" />
      <rect x="292" y="214" width="84" height="10" rx="5" fill="#16834B" fillOpacity="0.28" />
      <text x="303" y="222" fill="#C5F467" fontSize="7.2" fontFamily="Inter, sans-serif" fontWeight="700">
        CLAIM READY
      </text>
    </svg>
  );
}
