import { useState } from 'react'
import { Brain, SignIn, UserPlus } from '@phosphor-icons/react'
import { api } from '../api.js'


export default function Login({ onAuthenticated }) {
  const [isRegistering, setIsRegistering] = useState(false)
  const [username, setUsername] = useState('')
  const [password, setPassword] = useState('')
  const [role, setRole] = useState('EMPLOYEE')
  const [error, setError] = useState('')
  const [loading, setLoading] = useState(false)

  async function handleSubmit(event) {
    event.preventDefault() // stop the browser's default full-page form submit
    setError('')
    setLoading(true)

    try {
      const response = isRegistering
        ? await api.register(username, password, role)
        : await api.login(username, password)

      onAuthenticated(response.token, response.username, response.role)
    } catch (err) {
      setError(err.message)
    } finally {
      setLoading(false)
    }
  }

  return (
    <div className="login-shell">
      <div className="login-title">
        <Brain size={24} weight="duotone" />
        RAG Orchestrator
      </div>
      <div className="login-subtitle">
        {isRegistering ? 'Create an account to get started.' : 'Sign in to continue.'}
      </div>

      <div className="card">
        {error && <div className="error-banner">{error}</div>}

        <form onSubmit={handleSubmit}>
          <div className="field">
            <label htmlFor="username">Username</label>
            <input
              id="username"
              type="text"
              value={username}
              onChange={(e) => setUsername(e.target.value)}
              required
            />
          </div>

          <div className="field">
            <label htmlFor="password">Password</label>
            <input
              id="password"
              type="password"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              required
              minLength={6}
            />
          </div>

          {isRegistering && (
            <div className="field">
              <label htmlFor="role">Role</label>
              <select id="role" value={role} onChange={(e) => setRole(e.target.value)}>
                <option value="EMPLOYEE">Employee</option>
                <option value="ADMIN">Admin</option>
                <option value="VIEWER">Viewer</option>
              </select>
            </div>
          )}

          <button type="submit" className="btn" disabled={loading} style={{ width: '100%' }}>
            {loading ? 'Please wait…' : (
              <>
                {isRegistering ? <UserPlus size={16} weight="bold" /> : <SignIn size={16} weight="bold" />}
                {isRegistering ? 'Create account' : 'Sign in'}
              </>
            )}
          </button>
        </form>

        <div style={{ marginTop: 14, textAlign: 'center' }}>
          <button
            type="button"
            className="link-button"
            onClick={() => {
              setIsRegistering(!isRegistering)
              setError('')
            }}
          >
            {isRegistering ? 'Already have an account? Sign in' : "Don't have an account? Register"}
          </button>
        </div>
      </div>
    </div>
  )
}
