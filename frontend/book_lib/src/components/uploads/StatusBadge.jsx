// What's happening with an upload, as a small coloured label.
const BADGES = {
  draft: ['Draft', 'bg-mist text-muted'],
  submitted: ['Waiting for review', 'bg-lime text-forest'],
  published: ['Published', 'bg-sage text-forest'],
  rejected: ['Rejected', 'bg-mist text-rust'],
}

const StatusBadge = ({ status }) => {
  const [label, colours] = BADGES[status]
  return <span className={`inline-block shrink-0 rounded-full px-3 py-1 text-[11px] font-bold ${colours}`}>{label}</span>
}

export default StatusBadge
