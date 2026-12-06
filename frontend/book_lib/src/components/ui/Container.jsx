
const Container = ({children ,className=''}) => {
  return (
    <div className={`mx-auto max-w-[1440px] px-5 md:px-10 xl:px-20 ${className}`}>
    {children}
    </div>
  )
}

export default Container
