/** Show plain-text answers, model names and sources for a single repository snapshot. */
import { useEffect, useRef, useState } from 'react'
import { ArrowUp, ArrowUpRight, Compass, FileText, FolderTree, KeyRound, LoaderCircle, MessageSquarePlus, RotateCw, Workflow } from 'lucide-react'
import { ask } from '../api'
import CodePreview from './CodePreview'
import SourceList from './SourceList'

const prompts = [
  [FileText, 'What does this repository do?'],
  [KeyRound, 'Where is authentication handled?'],
  [Workflow, 'Where does the application start?'],
  [FolderTree, 'How is the code organized?'],
]

export default function ChatWindow({ repo, visible }) {
  const [messages, setMessages] = useState([])
  const [draft, setDraft] = useState('')
  const [searchOnly, setSearchOnly] = useState(false)
  const [stage, setStage] = useState('')
  const [busy, setBusy] = useState(false)
  const [selected, setSelected] = useState(null)
  const opener = useRef(null)
  const scroll = useRef(null)
  const input = useRef(null)

  useEffect(() => {
    if (visible) scroll.current.scrollTop = scroll.current.scrollHeight
  }, [messages, busy, visible])

  function closePreview() {
    setSelected(null)
    opener.current?.focus({ preventScroll: true })
  }

  useEffect(() => {
    if (!visible || !selected) return
    opener.current?.scrollIntoView({ block: 'nearest' })
    function escape(event) {
      if (event.key === 'Escape') closePreview()
    }
    document.addEventListener('keydown', escape)
    return () => document.removeEventListener('keydown', escape)
  }, [selected, visible])

  function send(text) {
    const question = text.trim()
    if (busy || !question) return
    const last = messages.at(-1)?.error ? null : messages.at(-1)
    const topic = messages.at(-2)?.question || ''
    const names = [...new Set(last?.sources.map(source => source.symbol).filter(Boolean))]
    const words = topic.match(/[\p{L}\p{N}_$]+/gu) || []
    const mentioned = names.filter(name => words.includes(name))
    const symbol = mentioned.length === 1 ? mentioned[0] : names.length === 1 ? names[0] : ''
    const request = {
      question, search_only: searchOnly,
      previous: last ? (topic.slice(0, 400) + '\n' + last.text.slice(0, 580)) : '',
      symbol: symbol.slice(0, 128),
    }
    setDraft('')
    submit(request, messages)
  }

  async function submit(request, history) {
    if (busy) return
    const pending = [...history, { question: request.question }]
    setSelected(null)
    setMessages(pending)
    setStage('searching')
    setBusy(true)
    try {
      const reply = await ask(repo.id, request, setStage)
      setMessages([...pending, { ...reply, request }])
    } catch (err) {
      setMessages([...pending, { error: err.message, request }])
    } finally {
      setBusy(false)
    }
  }

  function retry() {
    submit(messages.at(-1).request, messages.slice(0, -2))
  }

  return <section className="chat" hidden={!visible}>
    <div className="conversation">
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
            setMessages([]); setSelected(null); setDraft(''); input.current.focus()
          }}><MessageSquarePlus /> New chat</button>
          {messages.map((item, i) => item.question ? <div key={i} className="question">{item.question}</div> :
            item.error ? <div key={i} className="error ask-error" role="alert">
              {item.error}
              {i === messages.length - 1 && <button onClick={retry}><RotateCw /> Retry</button>}
            </div> : <article key={i}>
              <div className="byline"><Compass />CodeCompass <small>{item.model || 'Local search'}</small></div>
              <SourceList reply={item} selected={selected}
                onPreview={(source, button) => {
                  opener.current = button
                  setSelected(selected === source ? null : source)
                }}
                onRetry={item.retryable && i === messages.length - 1 ? retry : null} />
            </article>)}
          {busy && <p role="status" className="thinking"><LoaderCircle className="spin" /> {stage === 'writing' ? 'Writing answer…' : 'Searching code…'}</p>}
        </div>}
      </div>
      <div className="bottom">
        <label className="search-mode">
          <input type="checkbox" checked={searchOnly} disabled={busy}
            onChange={event => setSearchOnly(event.target.checked)} />
          Search only · Skip answer models
        </label>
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
    </div>
    {selected && visible && <CodePreview source={selected} busy={busy} onClose={closePreview}
      onCallers={name => send("What calls " + name + "?")} />}
  </section>
}
