# RAG Orchestrator (Spring Boot)

The Spring Boot layer sitting in front of the Python RAG service: authentication,
role-based access control, document management, async ingestion, and query
orchestration with audit logging.

## What this owns vs. what the Python service owns

| Concern | Owner |
|---|---|
| Chunking, embeddings, retrieval, generation, citations, confidence | Python RAG service |
| Who's allowed to log in, upload, query, delete | **This project** |
| Which documents a role can see (RBAC) | **This project** |
| Async ingestion jobs, status tracking | **This project** |
| Audit trail of every question asked | **This project** |

This app never touches embeddings or chunking — it calls the Python service's
REST API (`/query`, `/documents/upload`, `/documents/{source}`) as a black box.

## Architecture

```
Client (Swagger UI / curl / future frontend)
       │  Authorization: Bearer <jwt>
       ▼
JwtAuthenticationFilter → validates token → SecurityContext
       │
       ▼
Controller (Auth / Document / Query)
       │
       ▼
Service layer
       │
   ┌───┴────────────────────────┐
   ▼                             ▼
PostgreSQL                RagClientService (WebClient)
(users, documents,               │
 query_logs)                     ▼
                          Python RAG Service (localhost:8000)
```

## Database tables

- **`users`** — username, BCrypt password hash, role (ADMIN/EMPLOYEE/VIEWER)
- **`documents`** — filename, uploader, status (PENDING/PROCESSING/INDEXED/FAILED),
  access level (PUBLIC/INTERNAL)
- **`query_logs`** — every question asked, who asked it, the answer, status, confidence score

## Setup

**Prerequisites:** JDK 17+, Maven, Docker (for Postgres), and the Python RAG
service running separately on `localhost:8000`.

```bash
cd rag-orchestrator
docker compose up -d          # starts Postgres on localhost:5432
```

Environment variables (optional — sensible local defaults are baked into
`application.yml`, but override these for anything beyond local dev):

```bash
export JWT_SECRET="a-long-random-string-at-least-32-chars"
export DB_USERNAME=raguser
export DB_PASSWORD=ragpassword
export RAG_SERVICE_URL=http://localhost:8000
```

```bash
mvn spring-boot:run
```

App runs on `http://localhost:8080`. Swagger UI: `http://localhost:8080/swagger-ui.html`

## Trying it out

1. **Register** (`POST /api/auth/register`) — create a user with role `ADMIN`, `EMPLOYEE`, or `VIEWER`. Response includes a JWT.
2. In Swagger UI, click **Authorize** (top right), paste the token as `Bearer <token>`.
3. **Upload a document** (`POST /api/documents/upload`, ADMIN/EMPLOYEE only) — returns immediately with status `PENDING`.
4. **Poll status** (`GET /api/documents/{id}`) — watch it move `PENDING` → `PROCESSING` → `INDEXED`.
5. **Ask a question** (`POST /api/query`) — role determines which documents' filenames get sent to the Python service as `allowed_sources`. Try the same question as different roles (register a `VIEWER` and an `EMPLOYEE`) against a document marked `INTERNAL` — the `VIEWER` should get "I don't have enough information," the `EMPLOYEE` should get a real answer.
6. Check Postgres directly (or add an admin endpoint later) to see rows accumulating in `query_logs`.

## Key design decisions (things worth being able to explain)

- **Async via `@Async` + thread pool, not Kafka/RabbitMQ** — deliberate simplification. A message queue would add durability across restarts and horizontal scaling, at the cost of another service to run and explain. `@Async` gets the same non-blocking UX for a portfolio-scale project.
- **Access control enforced at the retrieval layer, not post-hoc** — `QueryService` resolves which document filenames a role can see and sends only those as `allowed_sources` to the Python service, which filters *during* the vector search itself. A VIEWER's query never retrieves so much as a chunk from an INTERNAL document.
- **`RagClientService.query()` returns a raw `Map`, not a strict DTO** — the Python response shape genuinely differs between "answered" and "low_confidence" results; forcing both into one rigid Java class added complexity without real benefit here.
- **File bytes are read into memory before the async handoff** — `MultipartFile`'s underlying storage isn't guaranteed to survive past the original HTTP request, so `DocumentService` reads it to a `byte[]` before kicking off the background job.
- **DocumentIngestionService is a separate class from DocumentService** — `@Async` only works across a Spring proxy boundary; a method calling itself internally would silently run synchronously instead.

## What's intentionally out of scope

Rate limiting and streaming responses were scoped out early — clean, natural
additions for a follow-up project rather than scope creep on this one.
