package com.varun.ragorchestrator.service;

import com.varun.ragorchestrator.entity.AccessLevel;
import com.varun.ragorchestrator.entity.Document;
import com.varun.ragorchestrator.entity.DocumentStatus;
import com.varun.ragorchestrator.entity.QueryLog;
import com.varun.ragorchestrator.repository.DocumentRepository;
import com.varun.ragorchestrator.repository.QueryLogRepository;
import lombok.RequiredArgsConstructor;
import org.springframework.stereotype.Service;

import java.util.List;
import java.util.Map;

/**
 * QueryService
 * ------------
 * This is where access control actually gets enforced (the thing we
 * discussed at length earlier — filtering must happen AT retrieval, not
 * as a post-hoc check). Here's exactly how:
 *
 *   1. Look at the caller's role (VIEWER vs EMPLOYEE/ADMIN)
 *   2. Resolve which AccessLevels that role is allowed to see
 *   3. Query Postgres for the filenames of all INDEXED documents matching
 *      those access levels
 *   4. Send THAT list as "allowed_sources" to the Python service
 *
 * The Python service's vector_store.search() then filters INSIDE the
 * similarity search using that list — a VIEWER's query literally never
 * retrieves so much as a chunk from an INTERNAL document, because it's
 * excluded before ranking happens, not hidden afterward.
 */
@Service
@RequiredArgsConstructor
public class QueryService {

    private final RagClientService ragClientService;
    private final DocumentRepository documentRepository;
    private final QueryLogRepository queryLogRepository;

    private static final List<AccessLevel> VIEWER_ACCESS = List.of(AccessLevel.PUBLIC);
    private static final List<AccessLevel> ELEVATED_ACCESS = List.of(AccessLevel.PUBLIC, AccessLevel.INTERNAL);

    public Map<String, Object> query(String question, String username, String role) {
        List<AccessLevel> allowedLevels = "VIEWER".equals(role) ? VIEWER_ACCESS : ELEVATED_ACCESS;

        List<String> allowedSources = documentRepository
                .findByAccessLevelInAndStatus(allowedLevels, DocumentStatus.INDEXED)
                .stream()
                .map(Document::getFilename)
                .toList();

        Map<String, Object> response = ragClientService.query(question, allowedSources);

        logQuery(question, username, response);

        return response;
    }

    @SuppressWarnings("unchecked")
    private void logQuery(String question, String username, Map<String, Object> response) {
        String status = (String) response.getOrDefault("status", "unknown");
        String answer = (String) response.get("answer");

        Double confidenceScore = null;
        Object confidenceObj = response.get("confidence");
        if (confidenceObj instanceof Map<?, ?> confidenceMap) {
            Object score = confidenceMap.get("composite_score");
            if (score instanceof Number number) {
                confidenceScore = number.doubleValue();
            }
        }

        QueryLog logEntry = QueryLog.builder()
                .askedBy(username)
                .question(question)
                .answer(answer)
                .status(status)
                .confidenceScore(confidenceScore)
                .build();

        queryLogRepository.save(logEntry);
    }
}
