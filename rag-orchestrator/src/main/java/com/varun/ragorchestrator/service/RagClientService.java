package com.varun.ragorchestrator.service;

import lombok.RequiredArgsConstructor;
import lombok.extern.slf4j.Slf4j;
import org.springframework.core.io.ByteArrayResource;
import org.springframework.http.HttpStatus;
import org.springframework.http.client.MultipartBodyBuilder;
import org.springframework.stereotype.Service;
import org.springframework.web.reactive.function.BodyInserters;
import org.springframework.web.reactive.function.client.WebClient;
import org.springframework.web.server.ResponseStatusException;

import java.util.List;
import java.util.Map;

/**
 * RagClientService
 * ----------------
 * The ONLY class in this Spring Boot app that talks HTTP to the Python
 * RAG service. Everything else (DocumentService, QueryService) calls
 * through here instead of using WebClient directly — this keeps the
 * "how do we call Python" details in one place, so if the Python API
 * changes, we only update this file.
 */
@Service
@RequiredArgsConstructor
@Slf4j
public class RagClientService {

    private final WebClient ragServiceWebClient;

    /**
     * Uploads a file to the Python service's /documents/upload endpoint.
     *
     * Takes raw bytes + filename rather than a MultipartFile — see the
     * explanation in DocumentIngestionService for why: MultipartFile's
     * underlying storage isn't safe to read from a background thread after
     * the original HTTP request has completed.
     */
    public void uploadDocument(byte[] fileBytes, String filename) {
        try {
            ByteArrayResource resource = new ByteArrayResource(fileBytes) {
                @Override
                public String getFilename() {
                    return filename;
                }
            };

            MultipartBodyBuilder builder = new MultipartBodyBuilder();
            builder.part("file", resource).filename(filename);

            ragServiceWebClient.post()
                    .uri("/documents/upload")
                    .body(BodyInserters.fromMultipartData(builder.build()))
                    .retrieve()
                    .toBodilessEntity()
                    .block();

        } catch (Exception e) {
            log.error("Failed to upload document to RAG service: {}", e.getMessage());
            throw new ResponseStatusException(
                    HttpStatus.BAD_GATEWAY,
                    "RAG service upload failed: " + e.getMessage()
            );
        }
    }

    public void deleteDocument(String filename) {
        try {
            ragServiceWebClient.delete()
                    .uri("/documents/{source}", filename)
                    .retrieve()
                    .toBodilessEntity()
                    .block();
        } catch (Exception e) {
            log.error("Failed to delete document from RAG service: {}", e.getMessage());
            throw new ResponseStatusException(
                    HttpStatus.BAD_GATEWAY,
                    "RAG service delete failed: " + e.getMessage()
            );
        }
    }

    /**
     * Calls the Python service's POST /query endpoint.
     *
     * We deliberately return a raw Map<String, Object> instead of a strict
     * Java DTO here. Why: the Python response shape genuinely differs
     * between an "answered" result (answer, sources, citations, confidence)
     * and a "low_confidence" result (message, what_was_found, suggestion) —
     * modeling both cleanly in a strict Java class adds complexity for
     * little benefit, since we're mostly passing this straight through to
     * our own client. QueryService below pulls out the handful of fields
     * it actually needs (answer, status, confidence score) for logging.
     */
    @SuppressWarnings("unchecked")
    public Map<String, Object> query(String question, List<String> allowedSources) {
        try {
            Map<String, Object> requestBody = Map.of(
                    "question", question,
                    "allowed_sources", allowedSources
            );

            return ragServiceWebClient.post()
                    .uri("/query")
                    .bodyValue(requestBody)
                    .retrieve()
                    .bodyToMono(Map.class)
                    .block();

        } catch (Exception e) {
            log.error("Failed to query RAG service: {}", e.getMessage());
            throw new ResponseStatusException(
                    HttpStatus.BAD_GATEWAY,
                    "RAG service query failed: " + e.getMessage()
            );
        }
    }
}

