/** Show plain-text answers, model names and sources for a single repository snapshot. */
import { useEffect, useRef, useState } from 'react'
import { ArrowUp, ArrowUpRight, Compass, FileText, FolderTree, LoaderCircle, MessageSquarePlus, Workflow } from 'lucide-react'
import { ask } from '../api'
import SourceList from './SourceList'

const prompts = [
  [FileText, 'What does this repository do?'],
  [FolderTree, 'How is the code organized?'],
  [Workflow, 'Where does the application start?'],
]

export default function ChatWindow({ repo, visible }) {
  const [messages, setMessages] = useState([])
  const [draft, setDraft] = useState('')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const scroll = useRef(null)
  const input = useRef(null)

  useEffect(() => {
    if (visible) scroll.current.scrollTop = scroll.current.scrollHeight
  }, [messages, busy, error, visible])

  async function send(text) {
    const question = text.trim()
    if (busy || !question) return
    setMessages(previous => [...previous, { question }])
    setBusy(true)
    setDraft('')
    setError('')
    try {
      const reply = await ask(repo.id, question)
      setMessages(previous => [...previous, reply])
    } catch (err) {
      setError(err.message)
      setDraft(current => current || question)
      setMessages(previous => previous.slice(0, -1))
    } finally {
      setBusy(false)
    }
  }

  return <section className="chat" hidden={!visible}>
    <div className="scroll" ref={scroll}>
      {!messages.length && <div className="welcome">
        <img src="/compass.svg" alt="" />
        <h1>Explore this repository</h1>
        <p>Ask a question and get answers with links to the code.</p>
        <div className="prompts">
          {prompts.map(([Icon, text]) => <button key={text} onClick={() => send(text)}>
            <Icon />{text}<ArrowUpRight />
          </button>)}
        </div>
      </div>}
      {messages.length > 0 && <div className="thread" aria-live="polite">
        <button className="clear" disabled={busy} onClick={() => {
          setMessages([]); setError(''); setDraft(''); input.current.focus()
        }}><MessageSquarePlus /> New chat</button>
        {messages.map((item, i) => item.question ? <div key={i} className="question">{item.question}</div> :
          <article key={i}>
            <div className="byline"><Compass />CodeCompass <small>{item.model || 'Local search'}</small></div>
            <div className="answer">{item.text}</div>
            <SourceList sources={item.sources} />
          </article>)}
        {busy && <p role="status" className="thinking"><LoaderCircle className="spin" /> Searching code and preparing an answer…</p>}
      </div>}
    </div>
    <div className="bottom">
      {error && <p className="error" role="alert">{error}</p>}
      <form className="composer" onSubmit={event => { event.preventDefault(); send(draft) }}>
        <textarea aria-label="Ask about this repository" placeholder="Ask about this repository…"
          ref={input} rows={1} maxLength={4000} value={draft} onChange={event => setDraft(event.target.value)}
          onKeyDown={event => {
            if (event.key === 'Enter' && !event.shiftKey && !event.nativeEvent.isComposing) {
              event.preventDefault()
              send(draft)
            }
          }} />
        <button aria-label="Send question" disabled={busy || !draft.trim()}>
          {busy ? <LoaderCircle className="spin" /> : <ArrowUp />}
        </button>
      </form>
      <small>Answers can contain mistakes. Check the linked sources.</small>
    </div>
  </section>
}
