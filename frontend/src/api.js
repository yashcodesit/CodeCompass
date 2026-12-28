/** Send workspace requests to FastAPI and return public JSON or readable errors. */
async function request(path, body, progress) {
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
  if (response.ok && progress) {
    const reader = response.body.pipeThrough(new TextDecoderStream()).getReader()
    let buffer = ''
    try {
      while (true) {
        const { done, value } = await reader.read()
        if (done) throw new Error('The answer stream ended early. Please try again.')
        const lines = (buffer + value).split('\n')
        buffer = lines.pop()
        for (const line of lines) {
          const event = JSON.parse(line)
          if (event.error) throw new Error(event.error)
          if (event.reply) return event.reply
          progress(event.stage)
        }
      }
    } finally {
      await reader.cancel().catch(() => {})
    }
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
export const ask = (id, body, progress) =>
  request('/' + encodeURIComponent(id) + '/ask/stream', { ...body, preview: true }, progress)
