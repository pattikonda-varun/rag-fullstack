import { useEffect, useState } from 'react'
import { UploadSimple, FileText, Trash, FolderOpen } from '@phosphor-icons/react'
import { api } from '../api.js'


export default function Documents({ token, role, notify }) {
  const [documents, setDocuments] = useState([])
  const [file, setFile] = useState(null)
  const [accessLevel, setAccessLevel] = useState('INTERNAL')
  const [uploading, setUploading] = useState(false)
  const [loadingList, setLoadingList] = useState(true)
  const [error, setError] = useState('')

  const canDelete = role === 'ADMIN'

  async function loadDocuments(isFirstLoad = false) {
    try {
      const docs = await api.listDocuments(token)
      setDocuments(docs)
    } catch (err) {
      setError(err.message)
    } finally {
      if (isFirstLoad) setLoadingList(false)
    }
  }

  useEffect(() => {
    loadDocuments(true)
    const interval = setInterval(() => loadDocuments(false), 3000)
    return () => clearInterval(interval)
  }, [])

  async function handleUpload(event) {
    event.preventDefault()
    if (!file) return

    setError('')
    setUploading(true)
    try {
      await api.uploadDocument(file, accessLevel, token)
      setFile(null)
      event.target.reset()
      notify(`"${file.name}" uploaded — indexing in the background.`, 'success')
      await loadDocuments()
    } catch (err) {
      setError(err.message)
    } finally {
      setUploading(false)
    }
  }

  async function handleDelete(doc) {
    try {
      await api.deleteDocument(doc.id, token)
      notify(`"${doc.filename}" deleted.`, 'success')
      await loadDocuments()
    } catch (err) {
      // A 403 here (blocked by the backend's @PreAuthorize) is the one
      // realistic way this can still fail even with the button hidden for
      // non-admins — e.g. a stale UI, or the button rendering right as a
      // role changes. Give a clear, specific reason either way.
      notify(err.message || 'Only admins can delete documents.', 'error')
    }
  }

  return (
    <div>
      <div className="card">
        <div className="card-heading">
          <UploadSimple size={17} weight="bold" />
          Upload a document
        </div>

        {error && <div className="error-banner">{error}</div>}

        <form onSubmit={handleUpload}>
          <div className="field">
            <label htmlFor="file">File</label>
            <input
              id="file"
              type="file"
              onChange={(e) => setFile(e.target.files[0])}
              required
            />
          </div>

          <div className="field">
            <label htmlFor="accessLevel">Access level</label>
            <select
              id="accessLevel"
              value={accessLevel}
              onChange={(e) => setAccessLevel(e.target.value)}
            >
              <option value="INTERNAL">Internal (Employee/Admin only)</option>
              <option value="PUBLIC">Public (everyone, including Viewer)</option>
            </select>
          </div>

          <button type="submit" className="btn" disabled={uploading || !file}>
            {uploading ? 'Uploading…' : (
              <>
                <UploadSimple size={16} weight="bold" />
                Upload
              </>
            )}
          </button>
        </form>
      </div>

      <div className="card">
        <div className="card-heading">
          <FileText size={17} weight="bold" />
          Documents
        </div>

        {loadingList ? (
          <>
            <div className="skeleton-row" />
            <div className="skeleton-row" />
          </>
        ) : documents.length === 0 ? (
          <div className="empty-state">
            <FolderOpen size={32} weight="light" className="empty-state-icon" />
            <div>No documents uploaded yet.</div>
          </div>
        ) : (
          documents.map((doc) => (
            <div className="doc-row" key={doc.id}>
              <div className="doc-name-group">
                <FileText size={18} weight="regular" className="doc-file-icon" />
                <div style={{ minWidth: 0 }}>
                  <div className="doc-name">{doc.filename}</div>
                  <div className="doc-meta">
                    {doc.accessLevel} · uploaded by {doc.uploadedBy}
                    {doc.failureReason && ` · ${doc.failureReason}`}
                  </div>
                </div>
              </div>
              <div className="doc-row-right">
                <span className={`status-badge status-${doc.status}`}>{doc.status}</span>
                {canDelete && (
                  <button className="link-button danger" onClick={() => handleDelete(doc)}>
                    <Trash size={15} weight="bold" />
                    Delete
                  </button>
                )}
              </div>
            </div>
          ))
        )}
      </div>
    </div>
  )
}
