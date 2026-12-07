import useApi from '../../hooks/useApi'
import UploadList from './UploadList'

// The EPUBs you uploaded, and how each is going. Nothing at all until there's one.
const YourUploads = () => {
  const { data: uploads } = useApi('/api/uploads')
  if (!uploads?.length) return null

  return (
    <section aria-labelledby="your-uploads" className="max-w-3xl">
      <h2 id="your-uploads" className="font-serif text-[28px] leading-tight">
        Your uploads
      </h2>
      <div className="mt-4">
        <UploadList uploads={uploads} />
      </div>
    </section>
  )
}

export default YourUploads
