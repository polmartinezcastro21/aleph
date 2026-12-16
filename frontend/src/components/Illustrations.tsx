/** Ilustraciones de cada apartado de Aleph (dibujadas en SVG). Toman los colores del tema:
 *  el acento que elijas en Apariencia y los colores de apoyo, en claro y en oscuro. */

const A = 'var(--accent)'
const SOFT = 'var(--accent-soft)'
const C5 = 'var(--c5)'
const C4 = 'var(--c4)'
const LINE = 'var(--border)'
const BG = 'var(--surface)'
const TXT = 'var(--muted)'

function Frame({ children, label }: { children: React.ReactNode; label: string }) {
  return (
    <svg viewBox="0 0 160 100" role="img" aria-label={label} className="illustration">
      {children}
    </svg>
  )
}

export function PortfoliosArt() {
  return (
    <Frame label="Monedas apiladas y una línea que sube">
      <path d="M14 82 L46 64 L70 72 L104 40 L146 22" fill="none" stroke={A} strokeWidth="4" strokeLinecap="round" strokeLinejoin="round" />
      <path d="M14 82 L46 64 L70 72 L104 40 L146 22 L146 92 L14 92 Z" fill={A} opacity="0.12" />
      <circle cx="146" cy="22" r="6" fill={A} />
      {[0, 1, 2, 3].map((i) => (
        <ellipse key={i} cx="40" cy={86 - i * 7} rx="16" ry="5" fill={i === 3 ? A : SOFT} stroke={A} strokeWidth="1.5" />
      ))}
      {[0, 1].map((i) => (
        <ellipse key={i} cx="72" cy={88 - i * 7} rx="12" ry="4" fill={SOFT} stroke={C5} strokeWidth="1.5" />
      ))}
    </Frame>
  )
}

export function GoalsArt() {
  return (
    <Frame label="Una montaña con una bandera en la cima">
      <path d="M8 92 L58 30 L80 54 L102 26 L152 92 Z" fill={SOFT} />
      <path d="M8 92 L58 30 L80 54 L102 26 L152 92" fill="none" stroke={A} strokeWidth="3" strokeLinejoin="round" />
      <path d="M50 40 L58 30 L66 40 L62 38 L58 42 L54 38 Z" fill={BG} opacity="0.9" />
      <line x1="102" y1="26" x2="102" y2="6" stroke={TXT} strokeWidth="2.5" strokeLinecap="round" />
      <path d="M102 7 L124 12 L102 18 Z" fill={A} />
      <path d="M20 92 Q40 74 62 80 T104 72" fill="none" stroke={C5} strokeWidth="2.5" strokeDasharray="4 5" strokeLinecap="round" />
    </Frame>
  )
}

export function ExpensesArt() {
  return (
    <Frame label="Una cartera con una tarjeta y monedas">
      <rect x="44" y="18" width="62" height="38" rx="6" fill={C5} opacity="0.85" transform="rotate(-10 75 37)" />
      <rect x="30" y="34" width="100" height="56" rx="10" fill={A} />
      <rect x="30" y="34" width="100" height="14" rx="7" fill={A} opacity="0.7" />
      <rect x="98" y="54" width="36" height="20" rx="8" fill={BG} />
      <circle cx="110" cy="64" r="4" fill={A} />
      <circle cx="140" cy="86" r="7" fill={SOFT} stroke={A} strokeWidth="1.5" />
      <circle cx="18" cy="84" r="5" fill={SOFT} stroke={C5} strokeWidth="1.5" />
    </Frame>
  )
}

export function TaxArt() {
  return (
    <Frame label="Un documento con un sello de porcentaje">
      <rect x="40" y="8" width="64" height="84" rx="6" fill={BG} stroke={LINE} strokeWidth="2" />
      {[24, 34, 44, 54].map((y, i) => (
        <rect key={y} x="50" y={y} width={i % 2 ? 30 : 44} height="4" rx="2" fill={LINE} />
      ))}
      <rect x="50" y="68" width="22" height="12" rx="2" fill={SOFT} />
      <circle cx="108" cy="66" r="20" fill={A} />
      <text x="108" y="73" textAnchor="middle" fontSize="20" fontWeight="700" fill="var(--on-accent)">%</text>
      <path d="M118 22 L134 14 M122 30 L140 28" stroke={C5} strokeWidth="2.5" strokeLinecap="round" />
    </Frame>
  )
}

export function RankingsArt() {
  return (
    <Frame label="Un podio con los puestos 1, 2 y 3">
      <rect x="22" y="52" width="38" height="40" rx="4" fill={C5} opacity="0.75" />
      <rect x="61" y="34" width="38" height="58" rx="4" fill={A} />
      <rect x="100" y="62" width="38" height="30" rx="4" fill={C4} opacity="0.7" />
      <text x="41" y="78" textAnchor="middle" fontSize="16" fontWeight="700" fill={BG}>2</text>
      <text x="80" y="62" textAnchor="middle" fontSize="18" fontWeight="700" fill="var(--on-accent)">1</text>
      <text x="119" y="83" textAnchor="middle" fontSize="15" fontWeight="700" fill={BG}>3</text>
      <path d="M80 8 L84 18 L95 18 L86 24 L90 34 L80 28 L70 34 L74 24 L65 18 L76 18 Z" fill={A} />
    </Frame>
  )
}

export function CompaniesArt() {
  return (
    <Frame label="Edificios de una ciudad">
      <rect x="16" y="44" width="26" height="48" rx="2" fill={SOFT} stroke={A} strokeWidth="1.5" />
      <rect x="46" y="18" width="30" height="74" rx="2" fill={A} />
      <rect x="80" y="34" width="26" height="58" rx="2" fill={C5} opacity="0.8" />
      <rect x="110" y="54" width="34" height="38" rx="2" fill={SOFT} stroke={C5} strokeWidth="1.5" />
      {[26, 36, 46, 56, 66, 76].map((y) => (
        <g key={y}>
          <rect x="51" y={y} width="7" height="5" rx="1" fill={BG} opacity="0.85" />
          <rect x="64" y={y} width="7" height="5" rx="1" fill={BG} opacity="0.85" />
        </g>
      ))}
      {[42, 54, 66].map((y) => (
        <rect key={y} x="86" y={y} width="14" height="5" rx="1" fill={BG} opacity="0.8" />
      ))}
      <line x1="8" y1="92" x2="152" y2="92" stroke={LINE} strokeWidth="2" />
    </Frame>
  )
}

export function FundsArt() {
  return (
    <Frame label="Un gráfico circular repartido en partes">
      <circle cx="62" cy="52" r="34" fill={SOFT} />
      <path d="M62 52 L62 18 A34 34 0 0 1 95 60 Z" fill={A} />
      <path d="M62 52 L95 60 A34 34 0 0 1 44 81 Z" fill={C5} opacity="0.85" />
      <path d="M62 52 L44 81 A34 34 0 0 1 36 30 Z" fill={C4} opacity="0.7" />
      <circle cx="62" cy="52" r="13" fill={BG} />
      {[0, 1, 2].map((i) => (
        <g key={i}>
          <rect x="110" y={30 + i * 16} width="8" height="8" rx="2" fill={[A, C5, C4][i]} />
          <rect x="122" y={32 + i * 16} width={28 - i * 6} height="4" rx="2" fill={LINE} />
        </g>
      ))}
    </Frame>
  )
}

export function LabArt() {
  return (
    <Frame label="Un matraz de laboratorio con burbujas">
      <path d="M66 10 L66 40 L40 84 Q36 92 46 92 L114 92 Q124 92 120 84 L94 40 L94 10" fill={BG} stroke={TXT} strokeWidth="2.5" strokeLinejoin="round" />
      <path d="M50 70 L110 70 L120 84 Q124 92 114 92 L46 92 Q36 92 40 84 Z" fill={A} />
      <line x1="60" y1="10" x2="100" y2="10" stroke={TXT} strokeWidth="3" strokeLinecap="round" />
      <circle cx="72" cy="80" r="4" fill={BG} opacity="0.7" />
      <circle cx="90" cy="76" r="3" fill={BG} opacity="0.6" />
      <circle cx="82" cy="58" r="4" fill={SOFT} stroke={A} strokeWidth="1.5" />
      <circle cx="92" cy="46" r="3" fill={SOFT} stroke={C5} strokeWidth="1.5" />
      <circle cx="76" cy="34" r="2.5" fill={SOFT} stroke={A} strokeWidth="1.5" />
    </Frame>
  )
}

export function AlertsArt() {
  return (
    <Frame label="Una campana sonando">
      <path d="M80 14 C60 14 52 30 52 48 L52 66 L44 76 L116 76 L108 66 L108 48 C108 30 100 14 80 14 Z" fill={A} />
      <circle cx="80" cy="84" r="8" fill={C5} />
      <circle cx="80" cy="12" r="4" fill={A} />
      <path d="M36 34 Q28 46 36 58 M124 34 Q132 46 124 58" fill="none" stroke={C5} strokeWidth="3" strokeLinecap="round" />
      <path d="M24 28 Q12 46 24 64 M136 28 Q148 46 136 64" fill="none" stroke={SOFT} strokeWidth="3" strokeLinecap="round" />
      <circle cx="108" cy="22" r="9" fill="var(--bad)" />
    </Frame>
  )
}

export function ExcelArt() {
  return (
    <Frame label="Una hoja de cálculo con celdas destacadas">
      <rect x="24" y="12" width="112" height="78" rx="6" fill={BG} stroke={LINE} strokeWidth="2" />
      <rect x="24" y="12" width="112" height="14" rx="6" fill={A} />
      {[40, 54, 68].map((y) => (
        <line key={y} x1="24" y1={y} x2="136" y2={y} stroke={LINE} strokeWidth="1.5" />
      ))}
      {[52, 80, 108].map((x) => (
        <line key={x} x1={x} y1="26" x2={x} y2="90" stroke={LINE} strokeWidth="1.5" />
      ))}
      <rect x="80" y="40" width="28" height="14" fill={SOFT} />
      <rect x="108" y="54" width="28" height="14" fill={A} opacity="0.35" />
      <path d="M58 82 L70 74 L84 78 L100 64 L128 60" fill="none" stroke={C5} strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round" />
    </Frame>
  )
}

export function HeroArt() {
  return (
    <svg viewBox="0 0 320 160" className="hero-art" aria-hidden="true">
      <defs>
        <linearGradient id="hero-fill" x1="0" y1="0" x2="0" y2="1">
          <stop offset="0" stopColor="var(--accent)" stopOpacity="0.35" />
          <stop offset="1" stopColor="var(--accent)" stopOpacity="0" />
        </linearGradient>
      </defs>
      {[40, 80, 120].map((y) => (
        <line key={y} x1="0" y1={y} x2="320" y2={y} stroke="var(--border)" strokeDasharray="3 6" />
      ))}
      <path d="M0 130 C40 120 60 128 90 104 S150 96 180 76 S240 70 270 40 S310 26 320 20 L320 160 L0 160 Z" fill="url(#hero-fill)" />
      <path d="M0 130 C40 120 60 128 90 104 S150 96 180 76 S240 70 270 40 S310 26 320 20" fill="none" stroke="var(--accent)" strokeWidth="3.5" strokeLinecap="round" />
      <circle cx="270" cy="40" r="6" fill="var(--accent)" />
      <circle cx="270" cy="40" r="14" fill="var(--accent)" opacity="0.18" />
    </svg>
  )
}

export function WealthArt() {
  return (
    <Frame label="Una casa, una hucha y una balanza">
      <path d="M18 58 L44 36 L70 58 L70 90 L18 90 Z" fill={SOFT} stroke={A} strokeWidth="2.5" strokeLinejoin="round" />
      <rect x="38" y="70" width="12" height="20" fill={A} opacity="0.7" />
      <ellipse cx="112" cy="72" rx="30" ry="20" fill={SOFT} stroke={A} strokeWidth="2.5" />
      <rect x="104" y="48" width="16" height="4" rx="2" fill={A} />
      <circle cx="126" cy="66" r="2.5" fill={TXT} />
      <path d="M92 90 L96 84 M128 90 L132 84" stroke={A} strokeWidth="3" strokeLinecap="round" />
      <circle cx="112" cy="30" r="9" fill={C5} opacity="0.85" />
      <text x="112" y="34" textAnchor="middle" fontSize="11" fontWeight="700" fill={BG}>€</text>
    </Frame>
  )
}

export function MacroArt() {
  return (
    <Frame label="Un globo terráqueo con un termómetro y una gráfica">
      <circle cx="58" cy="52" r="34" fill={SOFT} stroke={A} strokeWidth="2.5" />
      <path d="M24 52 H92 M58 18 V86 M34 30 Q58 44 82 30 M34 74 Q58 60 82 74" fill="none" stroke={A} strokeWidth="1.5" opacity="0.6" />
      <path d="M46 40 Q54 34 60 42 Q66 50 58 56 Q48 60 46 50 Z" fill={C5} opacity="0.7" />
      <rect x="112" y="14" width="12" height="62" rx="6" fill={BG} stroke={LINE} strokeWidth="2" />
      <rect x="115" y="40" width="6" height="36" rx="3" fill={C4} />
      <circle cx="118" cy="82" r="10" fill={C4} />
      <path d="M98 94 L114 88 L128 92 L150 80" fill="none" stroke={A} strokeWidth="3" strokeLinecap="round" />
    </Frame>
  )
}
