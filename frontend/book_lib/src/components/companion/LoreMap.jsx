import { forceCenter, forceCollide, forceLink, forceManyBody, forceSimulation, forceX, forceY } from 'd3-force'
import { useMemo, useState } from 'react'

// The map shows the entries you know most about; "Show all" adds the rest.
const MOST = 40

// Bigger for the entries you know more about.
const radiusOf = (entry) => 6 + Math.min(10, Math.sqrt(entry.facts) * 3)

const KIND_NAMES = { person: 'person', place: 'place', group: 'group', thing: 'thing' }

// One shape for each kind, so they differ without relying on colour.
const Shape = ({ kind, r, className }) => {
  if (kind === 'place') return <rect x={-r} y={-r} width={2 * r} height={2 * r} rx={2} className={className} />
  if (kind === 'group') return <polygon points={`0,${-r * 1.2} ${r * 1.1},${r * 0.8} ${-r * 1.1},${r * 0.8}`} className={className} />
  if (kind === 'thing') return <polygon points={`0,${-r * 1.2} ${r * 1.2},0 0,${r * 1.2} ${-r * 1.2},0`} className={className} />
  return <circle r={r} className={className} />
}

/** A kind's shape, small, for lists and the key. */
export const KindMark = ({ kind }) => (
  <svg width="12" height="12" viewBox="-7 -7 14 14" aria-hidden="true" className="shrink-0 self-center">
    <Shape kind={kind} r={4.5} className="fill-(--reader-current) stroke-(--reader-ink)" />
  </svg>
)

/**
 * Where everything goes: d3-force pushes the entries apart and pulls linked ones together, like
 * springs. It's worked out once (300 steps), not animated, so the map stays still.
 */
const layOut = (entries, links) => {
  const nodes = entries.map((entry) => ({ id: entry.key, entry }))
  const shown = new Set(nodes.map((node) => node.id))
  const edges = links.filter((link) => shown.has(link.source) && shown.has(link.target)).map((link) => ({ ...link }))
  const simulation = forceSimulation(nodes)
    .force(
      'link',
      forceLink(edges)
        .id((node) => node.id)
        .distance(90),
    )
    .force('charge', forceManyBody().strength(-260))
    .force('center', forceCenter(0, 0))
    // Pull loners in a little, so the map stays round instead of flying apart.
    .force('x', forceX(0).strength(0.07))
    .force('y', forceY(0).strength(0.07))
    .force(
      'collide',
      forceCollide((node) => radiusOf(node.entry) + 30),
    )
    .stop()
  for (let step = 0; step < 300; step += 1) simulation.tick()

  const xs = nodes.map((node) => node.x)
  const ys = nodes.map((node) => node.y)
  const pad = 70
  const left = Math.min(...xs) - pad
  const top = Math.min(...ys) - pad
  const width = Math.max(...xs) - left + pad
  const height = Math.max(...ys) - top + pad
  // forceLink has swapped each edge's source and target keys for the nodes themselves.
  return { nodes, edges, box: { left, top, width, height } }
}

/**
 * The lore map: everyone and everything you've met, with lines for how they're connected. Pointing
 * at (or tabbing to) one shows its connections' labels; choosing it opens its card.
 */
const LoreMap = ({ lore, onOpen }) => {
  const [showAll, setShowAll] = useState(false)
  const [active, setActive] = useState(null)

  const entries = useMemo(() => {
    const known = [...lore.entries].sort((a, b) => b.facts - a.facts || a.name.localeCompare(b.name))
    return showAll ? known : known.slice(0, MOST)
  }, [lore.entries, showAll])
  const { nodes, edges, box } = useMemo(() => layOut(entries, lore.links), [entries, lore.links])

  // Text stays about the same size on screen however big the map is.
  const scale = Math.max(1, box.width / 400)
  const isNear = (edge) => active && (edge.source.id === active || edge.target.id === active)

  return (
    <div className="flex flex-col gap-3">
      <svg
        viewBox={`${box.left} ${box.top} ${box.width} ${box.height}`}
        className="h-auto max-h-[62vh] w-full rounded-[5px] border border-(--reader-rule) bg-(--reader-page)"
        role="group"
        aria-label={`Map of ${nodes.length} people, places and things`}
      >
        {edges.map((edge, index) => (
          <line
            key={index}
            x1={edge.source.x}
            y1={edge.source.y}
            x2={edge.target.x}
            y2={edge.target.y}
            strokeWidth={(isNear(edge) ? 2 : 1.2) * scale}
            strokeDasharray={edge.kind === 'identity' ? `${4 * scale} ${3 * scale}` : undefined}
            className={isNear(edge) ? 'stroke-(--reader-muted)' : 'stroke-(--reader-rule)'}
          />
        ))}
        {edges.filter(isNear).map((edge, index) => (
          <text
            key={`label-${index}`}
            x={(edge.source.x + edge.target.x) / 2}
            y={(edge.source.y + edge.target.y) / 2}
            textAnchor="middle"
            fontSize={10 * scale}
            strokeWidth={3 * scale}
            className="fill-(--reader-muted) stroke-(--reader-page) [paint-order:stroke]"
          >
            {edge.label}
          </text>
        ))}
        {nodes.map((node) => {
          const r = radiusOf(node.entry) * Math.sqrt(scale)
          const { entry } = node
          return (
            <g
              key={node.id}
              transform={`translate(${node.x},${node.y})`}
              role="button"
              tabIndex={0}
              aria-label={`${entry.name}, ${KIND_NAMES[entry.kind]}${entry.facts ? `, ${entry.facts} ${entry.facts === 1 ? 'fact' : 'facts'}` : ''}`}
              className="cursor-pointer outline-none"
              onClick={() => onOpen(entry.key)}
              onKeyDown={(event) => {
                if (event.key === 'Enter' || event.key === ' ') {
                  event.preventDefault()
                  onOpen(entry.key)
                }
              }}
              onPointerEnter={() => setActive(node.id)}
              onPointerLeave={() => setActive(null)}
              onFocus={() => setActive(node.id)}
              onBlur={() => setActive(null)}
            >
              <Shape
                kind={entry.kind}
                r={r}
                className={`stroke-(--reader-ink) ${active === node.id ? 'fill-(--reader-ink)' : 'fill-(--reader-current)'}`}
              />
              <text
                y={r + 13 * scale}
                textAnchor="middle"
                fontSize={11 * scale}
                strokeWidth={3 * scale}
                className="fill-(--reader-ink) stroke-(--reader-page) font-medium [paint-order:stroke]"
              >
                {entry.name.length > 22 ? `${entry.name.slice(0, 21)}…` : entry.name}
              </text>
            </g>
          )
        })}
      </svg>

      <div className="flex flex-wrap items-center justify-between gap-3 text-[11px] text-(--reader-muted)">
        <p className="flex flex-wrap gap-3">
          {Object.keys(KIND_NAMES).map((kind) => (
            <span key={kind} className="flex items-center gap-1">
              <KindMark kind={kind} /> {kind}
            </span>
          ))}
          <span className="flex items-center gap-1">
            <svg width="16" height="6" aria-hidden="true">
              <line x1="0" y1="3" x2="16" y2="3" strokeDasharray="4 3" className="stroke-(--reader-muted)" />
            </svg>
            revealed to be
          </span>
        </p>
        {lore.entries.length > MOST && (
          <button type="button" className="cursor-pointer underline underline-offset-2 hover:text-(--reader-ink)" onClick={() => setShowAll(!showAll)}>
            {showAll ? `Show the ${MOST} you know best` : `Show all ${lore.entries.length}`}
          </button>
        )}
      </div>
    </div>
  )
}

export default LoreMap
