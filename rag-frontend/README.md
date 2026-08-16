# RAG Orchestrator — Frontend

A minimal React frontend for the RAG Orchestrator project: login, document
upload/management, and a chat interface with per-answer confidence
visualization.

## Setup

Requires Node.js (18+) and npm.

```bash
cd rag-frontend
npm install
npm run dev
```

Opens at `http://localhost:5173` by default.

**Before running:** make sure Spring Boot is running on `localhost:8080`
(see the `rag-orchestrator` project) and the Python RAG service is running
on `localhost:8000` (see `rag-service`). This frontend only talks to
Spring Boot — it never calls the Python service directly.

## What's here

```
src/
  main.jsx              entry point
  App.jsx                screen switching (Login vs. main app), auth state
  api.js                  every fetch() call to Spring Boot, in one place
  styles.css              all styling — plain CSS, no framework
  components/
    Login.jsx              login + register form
    Documents.jsx           upload form + document list, polls every 3s for status
    Chat.jsx                ask a question, shows answer + citations + confidence
    ConfidenceBadge.jsx     the confidence gauge + sub-score bars
```

## Design choices worth knowing

- **No routing library.** With only 2 screens after login, a plain `useState`
  for "which tab is active" is simpler than learning React Router on top of
  React itself. `App.jsx` just conditionally renders `<Documents />` or `<Chat />`.
- **No Redux/Context for state.** Auth token is passed down as a prop from
  `App.jsx` to whichever screen needs it — simple prop-drilling is fine at
  this size; a state management library would be solving a problem this
  app doesn't have.
- **Auth doesn't survive a page refresh.** The JWT lives only in React state.
  Reloading the page logs you out. This was a deliberate simplicity choice.
  To persist it, you'd store the token in `localStorage` on login and read
  it back in `App.jsx`'s initial state — a reasonable "next step" if asked
  about it, but adds real complexity (clearing it on logout, handling an
  expired stored token, etc.) that wasn't worth it for a portfolio demo.
- **Confidence bars are plain CSS, not a charting library.** A colored div
  at a percentage width IS a bar — pulling in a charting library for two
  small bars would be more dependency than the UI need justifies.
- **Documents list polls every 3 seconds.** This is what makes Spring Boot's
  `@Async` ingestion visible — you can watch a document move from PENDING
  to INDEXED live without manually refreshing.

## Trying the RBAC story

This is the best demo moment in the whole project:

1. Register an `ADMIN` or `EMPLOYEE` user, upload a document with access
   level `INTERNAL`.
2. Register a second user with role `VIEWER`.
3. Log in as the `VIEWER`, ask a question about that document's content.
4. You should get a low-confidence "not enough information" response —
   the `VIEWER`'s query never even retrieves chunks from `INTERNAL` docs,
   because Spring Boot's `QueryService` filters `allowed_sources` by role
   before it ever reaches the Python retrieval layer.
5. Log in as the `EMPLOYEE`/`ADMIN`, ask the same question — you should
   get a real, confident answer with citations.

## Deploying later

This is built with Vite, so it's Vercel-ready as-is — `npm run build`
produces a `dist/` folder Vercel can serve directly. The only change
needed before deploying is updating `BASE_URL` in `src/api.js` from
`localhost:8080` to your deployed Spring Boot URL.
