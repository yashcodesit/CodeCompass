/** Render verified source ranges as commit-specific GitHub links below an answer. */
import { ArrowUpRight, FileCode2 } from 'lucide-react'

export default function SourceList({ sources }) {
  if (!sources.length) return null
  return <div className="sources">
    <strong>Sources</strong>
    {sources.map(source => <a key={source.url} target="_blank" rel="noreferrer" href={source.url}>
      <FileCode2 />{source.path}:{source.start_line}–{source.end_line}<ArrowUpRight />
    </a>)}
  </div>
}
