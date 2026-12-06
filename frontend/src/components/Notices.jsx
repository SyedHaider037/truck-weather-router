import { noticeKind } from '../utils/risk'

export default function Notices({ notices }) {
  if (!notices.length) return null
  return (
    <div className="notices" role="status">
      {notices.map((text) => (
        <div key={text} className={`banner banner-${noticeKind(text)}`}>
          {text}
        </div>
      ))}
    </div>
  )
}
