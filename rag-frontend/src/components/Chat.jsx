import { useState } from 'react'
import { PaperPlaneTilt, Clock, BookOpen } from '@phosphor-icons/react'
import { api } from '../api.js'
import ConfidenceBadge from './ConfidenceBadge.jsx'


function formatDuration(ms) {
  if (ms < 1000) return `${Math.round(ms)} ms`
  return `${(ms / 1000).toFixed(1)}s`
}


export default function Chat({ token }) {
  const [question, setQuestion] = useState('')
  const [result, setResult] = useState(null)
  const [elapsedMs, setElapsedMs] = useState(null)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')

  async function handleSubmit(event) {
    event.preventDefault()
    if (!question.trim()) return

    setError('')
    setLoading(true)
    setResult(null)
    setElapsedMs(null)

    const startTime = performance.now()
    try {
      const response = await api.query(question, token)
      setElapsedMs(performance.now() - startTime)
      setResult(response)
    } catch (err) {
      setError(err.message)
    } finally {
      setLoading(false)
    }
  }

  return (
    <div>
      <div className="card">
        <form onSubmit={handleSubmit} className="chat-input-row">
          <input
            type="text"
            placeholder="Ask a question about your documents…"
            value={question}
            onChange={(e) => setQuestion(e.target.value)}
          />
          <button type="submit" className="btn" disabled={loading || !question.trim()}>
            {loading ? 'Asking…' : (
              <>
                <PaperPlaneTilt size={16} weight="fill" />
                Ask
              </>
            )}
          </button>
        </form>

        {error && <div className="error-banner" style={{ marginTop: 14 }}>{error}</div>}

        {loading && (
          <div className="loading-row">
            <span className="spinner" />
            Thinking…
          </div>
        )}

        {result && result.status === 'low_confidence' && (
          <div className="answer-block">
            {elapsedMs !== null && (
              <div className="answer-meta-row">
                <Clock size={13} />
                Answered in {formatDuration(elapsedMs)}
              </div>
            )}
            <div className="low-confidence-box">
              <strong>Not confident enough to answer.</strong>
              <p style={{ margin: '8px 0 0' }}>{result.message}</p>
              {result.what_was_found?.length > 0 && (
                <>
                  <p style={{ margin: '10px 0 4px', fontWeight: 600 }}>Related documents found:</p>
                  <ul style={{ margin: 0, paddingLeft: 18 }}>
                    {result.what_was_found.map((doc, i) => (
                      <li key={i}>{doc.source}{doc.section_heading ? ` — ${doc.section_heading}` : ''}</li>
                    ))}
                  </ul>
                </>
              )}
            </div>
            <ConfidenceBadge confidence={result.confidence} />
          </div>
        )}

        {result && result.status === 'answered' && (
          <div className="answer-block">
            {elapsedMs !== null && (
              <div className="answer-meta-row">
                <Clock size={13} />
                Answered in {formatDuration(elapsedMs)}
              </div>
            )}

            <div className="answer-text">{result.answer}</div>

            <ConfidenceBadge confidence={result.confidence} />

            {result.sources?.length > 0 && (
              <div className="sources-list">
                <div className="sources-heading">
                  <BookOpen size={15} weight="bold" />
                  Sources
                </div>
                {result.sources.map((source) => (
                  <div className="source-item" key={source.index}>
                    <span className="source-name">[{source.index}] {source.source}</span>
                    {source.section_heading && ` — ${source.section_heading}`}
                    {source.page_number && ` (page ${source.page_number})`}
                  </div>
                ))}
              </div>
            )}
          </div>
        )}
      </div>
    </div>
  )
}
