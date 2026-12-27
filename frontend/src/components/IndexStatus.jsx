/** Show actual service stages for the selected snapshot and offer a retry on failure. */
import { Check, LoaderCircle, TriangleAlert } from 'lucide-react'

const stages = { queued: 'Queued', cloning: 'Cloning repository', indexing: 'Embedding code', keywords: 'Building keyword index' }

export default function IndexStatus({ repo, retry }) {
  if (repo.status === 'failed') return <section className="progress" role="alert">
    <TriangleAlert /><h2>Indexing failed</h2>
    <p>{repo.commit ? 'Check for readable source files and make sure local models are available.' :
      'Check that the repository is public, exists and has at least one commit.'}</p>
    <button className="primary" onClick={retry}>Try again</button>
  </section>
  const current = Object.keys(stages).indexOf(repo.status)
  return <section className="progress" role="status">
    <h2>Indexing repository</h2>
    {Object.values(stages).map((name, i) => <div key={name} className={i > current ? 'muted' : ''}>
      {i < current ? <Check /> : i === current ? <LoaderCircle className="spin" /> : <span>○</span>}
      {name}
    </div>)}
    <p>{repo.chunks ? repo.chunks + ' chunks processed' : 'The first run may take a few minutes.'}</p>
  </section>
}
