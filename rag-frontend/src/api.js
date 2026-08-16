

const BASE_URL = 'http://localhost:8080/api'


async function request(path, { method = 'GET', body, token, isFormData = false } = {}) {
  const headers = {}

  if (!isFormData) {
    headers['Content-Type'] = 'application/json'
  }
  if (token) {
    headers['Authorization'] = `Bearer ${token}`
  }

  const response = await fetch(`${BASE_URL}${path}`, {
    method,
    headers,
    body: isFormData ? body : body ? JSON.stringify(body) : undefined,
  })

  // Some endpoints (like DELETE) return no body at all — guard against
  // trying to parse empty responses as JSON.
  const text = await response.text()
  const data = text ? JSON.parse(text) : null

  if (!response.ok) {
    const message = data?.message || data?.error || `Request failed (${response.status})`
    throw new Error(message)
  }

  return data
}

export const api = {
  register: (username, password, role) =>
    request('/auth/register', { method: 'POST', body: { username, password, role } }),

  login: (username, password) =>
    request('/auth/login', { method: 'POST', body: { username, password } }),

  listDocuments: (token) =>
    request('/documents', { token }),

  uploadDocument: (file, accessLevel, token) => {
    const formData = new FormData()
    formData.append('file', file)
    return request(`/documents/upload?accessLevel=${accessLevel}`, {
      method: 'POST',
      body: formData,
      token,
      isFormData: true,
    })
  },

  deleteDocument: (id, token) =>
    request(`/documents/${id}`, { method: 'DELETE', token }),

  query: (question, token) =>
    request('/query', { method: 'POST', body: { question }, token }),
}
