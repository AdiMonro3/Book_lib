import Container from './Container'

// A message in the middle of the page, for when there's nothing else to show there: logged out,
// or the wrong kind of account. `label` is the small heading above, and children are the buttons.
const Notice = ({ label, title, text, children }) => {
  return (
    <Container className="flex flex-col items-center py-32 text-center">
      <p className="text-[11px] font-bold text-muted">{label}</p>
      <h1 className="mt-4 font-serif text-[42px] leading-tight text-balance">{title}</h1>
      <p className="mt-3 max-w-md text-muted">{text}</p>
      {children && <div className="mt-8 flex flex-wrap justify-center gap-4">{children}</div>}
    </Container>
  )
}

export default Notice
