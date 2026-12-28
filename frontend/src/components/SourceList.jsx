/** Show snapshot lines as escaped text and link to the same commit on GitHub. */
import { ArrowUpRight } from 'lucide-react'

export default function SourceList({ sources, matches, disabled, onCallers }) {
  if (!sources.length) return null
  return <div className="sources">
    <strong>{matches ? 'Matches' : 'Sources'} · {sources.length}</strong>
    {sources.map(source => <div className="source" key={source.url}>
      <details>
        <summary>{source.path}:{source.start_line}–{source.end_line}</summary>
        {source.symbol && /^[\p{L}\p{N}_$]+$/u.test(source.symbol) &&
          <button className="callers" disabled={disabled} onClick={() => onCallers(source.symbol)}>
            Find callers of {source.symbol}
          </button>}
        <pre tabIndex={0}>{source.text?.split('\n').map((line, i) =>
          <span key={i}><b aria-hidden="true">{source.start_line + i}</b>{line}{'\n'}</span>
        )}</pre>
      </details>
      <a target="_blank" rel="noreferrer" href={source.url}
        aria-label={'Open ' + source.path + ' on GitHub'}>GitHub <ArrowUpRight /></a>
    </div>)}
  </div>
}
