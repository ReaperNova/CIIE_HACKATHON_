import type { RoleOption } from '@/utils/roles'

/*
 * The same paneer dish, drawn from above in the amount each role handles:
 * a full pot for donors, a batch of boxes for NGOs, one plate for a student.
 */
const steel = '#e6dcc8'
const steelEdge = '#cbbd9f'
const gravy = '#a3420c'
const paneer = '#fff4dc'
const leaf = '#2f7d4f'

type Piece = [x: number, y: number, angle: number]

function Paneer({ pieces, size }: { pieces: Piece[]; size: number }) {
  return pieces.map(([x, y, angle]) => (
    <rect
      key={`${x}-${y}`}
      x={x - size / 2}
      y={y - size / 2}
      width={size}
      height={size}
      rx={size / 5}
      fill={paneer}
      transform={`rotate(${angle} ${x} ${y})`}
    />
  ))
}

function Leaves({ pieces, size }: { pieces: Piece[]; size: number }) {
  return pieces.map(([x, y, angle]) => (
    <ellipse
      key={`${x}-${y}`}
      cx={x}
      cy={y}
      rx={size}
      ry={size / 2}
      fill={leaf}
      transform={`rotate(${angle} ${x} ${y})`}
    />
  ))
}

const potPaneer: Piece[] = [
  [112, 86, 18], [164, 70, -12], [214, 92, 32], [80, 132, -24], [134, 130, 40],
  [188, 134, 8], [240, 140, -30], [90, 186, 12], [146, 184, -16], [200, 190, 26],
  [124, 232, 34], [176, 240, -8], [226, 218, 14],
]
const potLeaves: Piece[] = [
  [140, 100, 30], [192, 106, -40], [108, 158, 70], [164, 158, -20], [216, 164, 50],
  [118, 208, -35], [174, 212, 15], [150, 256, 60], [246, 184, -65], [78, 160, 20],
]

function Pot() {
  return (
    <svg viewBox="0 0 320 320" className="size-full">
      <rect x="0" y="126" width="320" height="68" rx="22" fill={steelEdge} />
      <rect x="10" y="140" width="300" height="40" rx="12" fill="#f58a32" />
      <circle cx="160" cy="160" r="142" fill={steel} />
      <circle cx="160" cy="160" r="128" fill={steelEdge} />
      <circle cx="160" cy="160" r="120" fill={gravy} />
      <Paneer pieces={potPaneer} size={32} />
      <Leaves pieces={potLeaves} size={8} />
    </svg>
  )
}

function Boxes() {
  return (
    <svg viewBox="0 0 216 200" className="size-full">
      {[0, 1, 2, 3, 4, 5].map((box) => (
        <g key={box} transform={`translate(${(box % 3) * 74} ${Math.floor(box / 3) * 104})`}>
          <rect width="68" height="96" rx="12" fill={steelEdge} />
          <rect x="4" y="4" width="60" height="88" rx="9" fill="#fffdf8" />
          <g
            className="origin-center motion-safe:animate-serve [transform-box:fill-box]"
            style={{ animationDelay: `${250 + box * 90}ms` }}
          >
            <rect x="9" y="9" width="50" height="78" rx="6" fill={gravy} />
            <Paneer pieces={[[25, 27, 16], [43, 45, -20], [24, 64, 34]]} size={17} />
            <Leaves pieces={[[43, 24, 40], [43, 70, -30]]} size={5} />
          </g>
        </g>
      ))}
    </svg>
  )
}

function Plate() {
  return (
    <svg viewBox="0 0 200 200" className="size-full">
      <circle cx="100" cy="100" r="98" fill={steelEdge} />
      <circle cx="100" cy="100" r="93" fill={steel} />
      <circle cx="100" cy="100" r="76" fill="#f6ecd9" />
      <g
        className="origin-center motion-safe:animate-serve [transform-box:fill-box]"
        style={{ animationDelay: '900ms' }}
      >
        <circle cx="100" cy="100" r="58" fill={gravy} />
        <Paneer pieces={[[80, 76, 18], [122, 84, -24], [74, 118, -12], [114, 126, 34]]} size={25} />
        <Leaves pieces={[[100, 102, 30], [100, 64, -20], [140, 112, 70], [94, 146, 10]]} size={7} />
      </g>
    </svg>
  )
}

const art = { DONOR: Pot, NGO: Boxes, STUDENT: Plate }

export function ServingArt({ role, className }: { role: RoleOption['role']; className?: string }) {
  const Art = art[role]
  return (
    <div aria-hidden className={className}>
      <Art />
    </div>
  )
}
