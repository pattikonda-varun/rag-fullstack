import { useState } from 'react'
import { Brain, Files, ChatCircle } from '@phosphor-icons/react'
import Login from './components/Login.jsx'
import Documents from './components/Documents.jsx'
import Chat from './components/Chat.jsx'
import Toast from './components/Toast.jsx'


export default function App() {
  const [auth, setAuth] = useState(null)
  const [activeTab, setActiveTab] = useState('documents')
  const [toast, setToast] = useState(null)

  function handleAuthenticated(token, username, role) {
    setAuth({ token, username, role })
  }

  function handleLogout() {
    setAuth(null)
    setActiveTab('documents')
  }

  // Passed down to child screens so they can show a transient notification
  // without each one re-implementing its own toast logic.
  function notify(message, type = 'info') {
    setToast({ message, type, id: Date.now() })
  }

  if (!auth) {
    return <Login onAuthenticated={handleAuthenticated} />
  }

  return (
    <div className="app-shell">
      <div className="app-header">
        <div className="app-title">
          <Brain size={22} weight="duotone" />
          RAG Orchestrator
        </div>
        <div className="app-user">
          {auth.username}
          <span className="role-pill">{auth.role}</span>
          <button className="logout-link" onClick={handleLogout}>Log out</button>
        </div>
      </div>

      <div className="tab-bar">
        <button
          className={`tab-button ${activeTab === 'documents' ? 'active' : ''}`}
          onClick={() => setActiveTab('documents')}
        >
          <Files size={17} weight="bold" />
          Documents
        </button>
        <button
          className={`tab-button ${activeTab === 'chat' ? 'active' : ''}`}
          onClick={() => setActiveTab('chat')}
        >
          <ChatCircle size={17} weight="bold" />
          Chat
        </button>
      </div>

      {activeTab === 'documents' && (
        <Documents token={auth.token} role={auth.role} notify={notify} />
      )}
      {activeTab === 'chat' && <Chat token={auth.token} />}

      <Toast toast={toast} onDismiss={() => setToast(null)} />
    </div>
  )
}
