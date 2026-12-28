/** Manage repository selection, asynchronous indexing and per-snapshot chats. */
import { useEffect, useRef, useState } from 'react'
import { ArrowUpRight, BookMarked, Compass, GitCommitHorizontal, LoaderCircle, Menu, Plus, X } from 'lucide-react'
import { listRepos, getRepo } from './api'
import RepoForm from './components/RepoForm'
import IndexStatus from './components/IndexStatus'
import ChatWindow from './components/ChatWindow'

const nameOf = repo => repo.url.split('/').slice(-2).join('/')
const pending = repo => !['ready', 'failed'].includes(repo.status)

export default function App() {
  const [repos, setRepos] = useState(null)
  const [selected, setSelected] = useState(localStorage.getItem('snapshot'))
  const [menu, setMenu] = useState(false)
  const [error, setError] = useState('')
  const [initial, setInitial] = useState(null)
  const dialog = useRef(null)
  const active = repos?.find(r => r.id === selected) || repos?.[0]

  const [refresh, setRefresh] = useState(0)

  useEffect(() => {
    let stopped = false
    listRepos().then(items => {
      if (!stopped) {
        setError('')
        setRepos(items)
      }
    }).catch(err => {
      if (!stopped) setError(err.message)
    })
    return () => { stopped = true }
  }, [refresh])

  useEffect(() => {
    if (!repos?.some(pending)) return
    let stopped = false
    let timer
    async function poll() {
      try {
        const updates = await Promise.all(repos.filter(pending).map(r => getRepo(r.id)))
        if (stopped) return
        setError('')
        setRepos(current => current.map(r => updates.find(u => u.id === r.id) || r))
      } catch (err) {
        if (!stopped) {
          setError(err.message)
          timer = setTimeout(poll, 4000)
        }
      }
    }
    timer = setTimeout(poll, 1500)
    return () => { stopped = true; clearTimeout(timer) }
  }, [repos])

  function select(repo) {
    setSelected(repo.id)
    localStorage.setItem('snapshot', repo.id)
    setMenu(false)
  }

  function started(repo) {
    setRepos(current => [repo, ...current])
    select(repo)
    dialog.current.close()
  }

  function openForm(url = '') {
    setInitial(url)
    setMenu(false)
    dialog.current.showModal()
  }

  return <div className="workspace">
    {menu && <button className="scrim" aria-label="Close menu" onClick={() => setMenu(false)} />}
    <aside className={menu ? 'open' : ''}>
      <div className="brand"><span><Compass /></span>CodeCompass
        <button className="icon mobile" aria-label="Close sidebar" onClick={() => setMenu(false)}><X /></button>
      </div>
      <button className="primary" disabled={!repos} onClick={() => openForm()}><Plus /> Add repository</button>
      <h3>Repositories</h3>
      <nav>
        {repos?.map(repo => <button key={repo.id} onClick={() => select(repo)}
          aria-current={active?.id === repo.id} title={nameOf(repo)}>
          <BookMarked />
          <span>{nameOf(repo).split('/')[1]}<small>{nameOf(repo).split('/')[0]} · {repo.status === 'ready' ? 'ID ' + repo.id.slice(0,7) : repo.status}</small></span>
          <i className={repo.status} aria-label={repo.status} />
        </button>)}
        {repos?.length === 0 && <p>No repositories yet</p>}
      </nav>
      <a className="project" href="https://github.com/yashcodesit/CodeCompass" target="_blank" rel="noreferrer">
        CodeCompass on GitHub <ArrowUpRight />
      </a>
    </aside>
    <main>
      <header>
        <button className="icon mobile" aria-label="Open repositories" onClick={() => setMenu(true)}><Menu /></button>
        {active ? <>
          <BookMarked />
          <a className="repo-name" href={active.url} target="_blank" rel="noreferrer">{nameOf(active)}</a>
          {active.commit && <a className="commit" href={active.url + '/commit/' + active.commit}
            target="_blank" rel="noreferrer"><GitCommitHorizontal />{active.commit.slice(0,7)}</a>}
          <span className="state"><i className={active.status} />{active.status === 'ready' ? 'Indexed' : active.status}</span>
        </> : <b>CodeCompass</b>}
      </header>
      {error && <div className="banner" role="alert">{error} <button onClick={() => { setError(''); setRefresh(value => value + 1) }}>Retry</button></div>}
      {!repos && !error && <LoaderCircle className="center spin" aria-label="Loading repositories" />}
      {repos?.length === 0 && <div className="center"><RepoForm onStart={started} /></div>}
      {active && active.status !== 'ready' && <div className="center">
        <IndexStatus repo={active} retry={() => openForm(active.url)} />
      </div>}
      {repos?.filter(r => r.status === 'ready').map(repo =>
        <ChatWindow key={repo.id} repo={repo} visible={repo.id === active.id} />)}
    </main>
    <dialog ref={dialog} aria-label="Add a repository" onClose={() => setInitial(null)}>
      {initial !== null && <RepoForm initial={initial} onStart={started} onClose={() => dialog.current.close()} />}
    </dialog>
  </div>
}
