/** Show the indexed range beside the thread or in a modal on smaller screens. */
import { useEffect, useRef, useState } from 'react'
import { ArrowUpRight, FileCode2, WrapText, X } from 'lucide-react'

export default function CodePreview({ source, onClose, onCallers, busy }) {
  const dialog = useRef(null)
  const [wrap, setWrap] = useState(true)

  useEffect(() => {
    const panel = dialog.current
    const narrow = window.matchMedia('(max-width: 1050px)')
    function display() {
      panel.close()
      if (narrow.matches) panel.showModal()
      else panel.show()
    }
    display()
    narrow.addEventListener('change', display)
    return () => {
      narrow.removeEventListener('change', display)
      panel.close()
    }
  }, [])

  return <dialog className="preview" ref={dialog} aria-label="Code preview"
    onCancel={event => { event.preventDefault(); onClose() }}>
    <div className="preview-title">
      <FileCode2 /> Code preview
      <button className="icon" aria-label="Close preview" onClick={onClose}><X /></button>
    </div>
    <div className="preview-path">{source.path}</div>
    <div className="preview-tools">
      <span>Lines {source.start_line}–{source.end_line}</span>
      <button aria-pressed={wrap} onClick={() => setWrap(!wrap)}><WrapText /> Wrap</button>
      <a href={source.url} target="_blank" rel="noreferrer">GitHub <ArrowUpRight /></a>
    </div>
    <pre tabIndex={0} className={wrap ? 'wrapped' : ''} key={source.url}>
      <code>{source.text.split('\n').map((line, i) =>
        <mark key={i}><b aria-hidden="true">{source.start_line + i}</b><span>{line || ' '}</span></mark>
      )}</code>
    </pre>
    {source.symbol && /^[\p{L}\p{N}_$]+$/u.test(source.symbol) &&
      <button className="callers" disabled={busy} onClick={() => onCallers(source.symbol)}>
        Find callers of {source.symbol}
      </button>}
  </dialog>
}
