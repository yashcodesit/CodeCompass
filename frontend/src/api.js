/** Send workspace requests to FastAPI and return public JSON or readable errors. */
async function request(path, body) {
  let response
  try {
    response = await fetch('/api/repos' + path, body && {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(body),
    })
  } catch {
    throw new Error('Cannot reach the local API. Check that Uvicorn is running.')
  }
  const data = await response.json().catch(() => null)
  if (!response.ok || !data) {
    const detail = data?.detail
    throw new Error(typeof detail === 'string' ? detail :
      detail?.[0]?.msg || 'The local API did not respond. Check the server and try again.')
  }
  return data
}

export const listRepos = () => request('')
export const startIndex = url => request('', { url })
export const getRepo = id => request('/' + encodeURIComponent(id))
export const ask = (id, question) => request('/' + encodeURIComponent(id) + '/ask', { question })
