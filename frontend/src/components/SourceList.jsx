/** Keep each claim linked to the source positions verified by the server. */
import { useEffect, useState } from 'react'
import { Check, Copy, FileCode2, RotateCw } from 'lucide-react'

function CopyAnswer({ reply }) {
  const [status, setStatus] = useState('')
  useEffect(() => {
    if (!status) return
    const timer = setTimeout(() => setStatus(''), 2400)
    return () => clearTimeout(timer)
  }, [status])

  async function copy() {
    try {
      const links = reply.sources.map(source => source.url)
      await navigator.clipboard.writeText([reply.text, ...links].join('\n\n'))
      setStatus('Copied')
    } catch {
      setStatus('Copy blocked. Select the text to copy.')
    }
  }

  return <button onClick={copy} aria-live="polite">
    {status === 'Copied' ? <Check /> : <Copy />}{status || 'Copy answer'}
  </button>
}

export default function SourceList({ reply, selected, onPreview, onRetry }) {
  const claims = reply.claims || [{
    text: reply.text, source_indices: reply.sources.map((_, i) => i),
  }]
  return <>
    {claims.map((claim, i) => <div className="claim" key={i}>
      <div className="answer">{claim.text}</div>
      {claim.source_indices.length > 0 && <div className="sources">
        {claim.source_indices.map(index => {
          const source = reply.sources[index]
          return <button key={index} aria-pressed={selected === source}
            onClick={event => onPreview(source, event.currentTarget)}>
            <FileCode2 /><span>{source.path}</span>
            <b>L{source.start_line}–{source.end_line}</b>
          </button>
        })}
      </div>}
    </div>)}
    <div className="answer-actions">
      <CopyAnswer reply={reply} />
      {onRetry && <button onClick={onRetry}><RotateCw /> Retry answer</button>}
    </div>
  </>
}
