package com.varun.ragorchestrator.service;

import com.varun.ragorchestrator.entity.Document;
import com.varun.ragorchestrator.entity.DocumentStatus;
import com.varun.ragorchestrator.repository.DocumentRepository;
import lombok.RequiredArgsConstructor;
import lombok.extern.slf4j.Slf4j;
import org.springframework.scheduling.annotation.Async;
import org.springframework.stereotype.Service;

import java.time.Instant;

/**
 * DocumentIngestionService
 * -------------------------
 * The actual background work lives here, separated into its own class
 * (not a method on DocumentService) for an important, easy-to-miss reason:
 *
 * @Async only works when the annotated method is called FROM A DIFFERENT
 * SPRING BEAN than the one it's defined in. Spring implements @Async using
 * a proxy — when DocumentService calls this class's method (a call that
 * crosses bean boundaries), Spring's proxy intercepts it and hands the work
 * to the thread pool. If this method lived directly on DocumentService and
 * DocumentService called its own method internally, the proxy would never
 * get involved, @Async would silently do nothing, and the call would just
 * run synchronously like normal — a classic, confusing Spring gotcha.
 */
@Service
@RequiredArgsConstructor
@Slf4j
public class DocumentIngestionService {

    private final DocumentRepository documentRepository;
    private final RagClientService ragClientService;

    /**
     * Runs on a thread from "ingestionTaskExecutor" (defined in AsyncConfig),
     * NOT on the thread handling the original HTTP request. By the time
     * this method executes, the controller has likely already returned its
     * "202 Accepted, status: PENDING" response to the client.
     */
    @Async("ingestionTaskExecutor")
    public void ingestAsync(Long documentId, byte[] fileBytes, String filename) {
        log.info("Starting async ingestion for document {} ({}) on thread {}",
                documentId, filename, Thread.currentThread().getName());

        Document document = documentRepository.findById(documentId).orElse(null);
        if (document == null) {
            log.error("Document {} disappeared before ingestion could run", documentId);
            return;
        }

        document.setStatus(DocumentStatus.PROCESSING);
        documentRepository.save(document);

        try {
            ragClientService.uploadDocument(fileBytes, filename);

            document.setStatus(DocumentStatus.INDEXED);
            document.setIndexedAt(Instant.now());
            log.info("Document {} ({}) indexed successfully", documentId, filename);

        } catch (Exception e) {
            document.setStatus(DocumentStatus.FAILED);
            document.setFailureReason(e.getMessage());
            log.error("Document {} ({}) failed to index: {}", documentId, filename, e.getMessage());
        }

        documentRepository.save(document);
    }
}
