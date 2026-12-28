/** Collect a public GitHub URL and pass the queued snapshot back to App. */
import { useState } from 'react'
import { ArrowRight, GitFork, LoaderCircle, X } from 'lucide-react'
import { startIndex } from '../api'

export default function RepoForm({ onStart, onClose, initial = '' }) {
  const [url, setUrl] = useState(initial)
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)

  async function submit(event) {
    event.preventDefault()
    setError('')
    setBusy(true)
    try {
      onStart(await startIndex(url.trim()))
    } catch (err) {
      setError(err.message)
      setBusy(false)
    }
  }

  return <form className="repo-form" onSubmit={submit}>
    {onClose && <button className="icon close" type="button" aria-label="Close" onClick={onClose}
      disabled={busy}><X /></button>}
    <div className="tile"><GitFork /></div>
    <h2>Add a repository</h2>
    <p>Index a public GitHub repository to ask questions about its code.</p>
    <label htmlFor="url">GitHub URL</label>
    <input id="url" autoFocus required maxLength={256} type="url" placeholder="https://github.com/owner/repo"
      value={url} onChange={event => { setUrl(event.target.value); setError('') }} disabled={busy} />
    {error && <p className="error" role="alert">{error}</p>}
    <button className="primary" disabled={busy || !url.trim()}>
      {busy ? <><LoaderCircle className="spin" /> Starting…</> : <>{error ? 'Retry indexing' : 'Index repository'} <ArrowRight /></>}
    </button>
  </form>
}
