import bookIcon from '../../assets/icons/book.svg'
import { FEATURED_COVERS } from '../../data/books'

// Turns a Figma pixel number into a size that scales with the green shape.
// The shape is 623px wide in Figma, so at full size u(10) is exactly 10px.
const u = (px) => `${(px / 623) * 100}cqw`

const FeaturedCover = ({ cover }) => {
  return (
    <div
      className="absolute overflow-hidden rounded-cover"
      style={{
        left: u(cover.x),
        top: u(cover.y),
        width: u(cover.width),
        height: u(cover.height),
        rotate: `${cover.rotate}deg`,
        backgroundColor: cover.bg,
        color: cover.ink,
      }}
    >
      {/* SPINE */}
      <div className="absolute inset-y-0 bg-current opacity-18" style={{ left: u(6), width: u(2) }} />

      {/* FRAME */}
      <div className="absolute border-[0.7px]" style={{ inset: u(18) }} />

      {/* LABEL */}
      <p className="absolute font-medium" style={{ left: u(27), top: u(32), fontSize: u(9) }}>
        THE SHELF COLLECTION
      </p>

      {/* TITLE */}
      <div
        className="absolute font-serif leading-tight"
        style={{ left: u(27), right: u(27), top: u(78), fontSize: u(cover.titleSize) }}
      >
        {cover.lines.map((line) => (
          <p key={line}>{line}</p>
        ))}
      </div>

      {/* DASH + AUTHOR, pinned to the bottom */}
      <div className="absolute" style={{ left: u(27), right: u(27), bottom: u(36) }}>
        <p className="text-center font-serif leading-none" style={{ fontSize: u(36) }}>
          —
        </p>
        <p className="font-medium" style={{ marginTop: u(28), fontSize: u(10) }}>
          {cover.author}
        </p>
      </div>
    </div>
  )
}

const FeaturedCovers = () => {
  return (
    <div className="@container relative aspect-[623/520] w-full max-w-[623px] overflow-hidden rounded-blob bg-sage">
      <div aria-hidden="true">
        {FEATURED_COVERS.map((cover) => (
          <FeaturedCover key={cover.bookId} cover={cover} />
        ))}
      </div>

      <p
        className="absolute hidden h-[46px] -translate-x-1/2 items-center gap-3 whitespace-nowrap rounded-[24px] bg-paper px-5 text-[13px] sm:flex"
        style={{ left: u(326), top: u(439) }}
      >
        <img src={bookIcon} alt="" className="size-5" />
        Old favorites. New discoveries.
      </p>
    </div>
  )
}

export default FeaturedCovers
