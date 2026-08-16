package com.varun.ragorchestrator.controller;

import com.varun.ragorchestrator.dto.DocumentResponse;
import com.varun.ragorchestrator.entity.AccessLevel;
import com.varun.ragorchestrator.service.DocumentService;
import io.swagger.v3.oas.annotations.Operation;
import io.swagger.v3.oas.annotations.tags.Tag;
import lombok.RequiredArgsConstructor;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.security.core.Authentication;
import org.springframework.web.bind.annotation.*;
import org.springframework.web.multipart.MultipartFile;

import java.util.List;


@RestController
@RequestMapping("/api/documents")
@RequiredArgsConstructor
@Tag(name = "Documents", description = "Upload, list, and manage indexed documents")
public class DocumentController {

    private final DocumentService documentService;

    @PostMapping(value = "/upload", consumes = MediaType.MULTIPART_FORM_DATA_VALUE)
    @PreAuthorize("hasAnyRole('ADMIN', 'EMPLOYEE')")
    @Operation(summary = "Upload a document", description = "ADMIN or EMPLOYEE only. Returns immediately with status PENDING — ingestion runs in the background. Poll GET /api/documents/{id} to check progress.")
    public ResponseEntity<DocumentResponse> upload(
            @RequestParam("file") MultipartFile file,
            @RequestParam(value = "accessLevel", defaultValue = "INTERNAL") AccessLevel accessLevel,
            Authentication authentication
    ) {
        String uploadedBy = authentication.getName();
        DocumentResponse response = documentService.uploadDocument(file, uploadedBy, accessLevel);
        // 202 Accepted, not 200 OK — signals "request accepted, processing
        // not yet complete," which is the accurate status for an async flow.
        return ResponseEntity.accepted().body(response);
    }

    @GetMapping
    @Operation(summary = "List all documents", description = "Any authenticated user can see document metadata (not the content).")
    public ResponseEntity<List<DocumentResponse>> list() {
        return ResponseEntity.ok(documentService.listDocuments());
    }

    @GetMapping("/{id}")
    @Operation(summary = "Get a single document's status", description = "Poll this after upload to check PENDING -> PROCESSING -> INDEXED/FAILED")
    public ResponseEntity<DocumentResponse> get(@PathVariable Long id) {
        return ResponseEntity.ok(documentService.getDocument(id));
    }

    @DeleteMapping("/{id}")
    @PreAuthorize("hasRole('ADMIN')")
    @Operation(summary = "Delete a document", description = "ADMIN only. Removes it from both Postgres and the RAG service's vector store.")
    public ResponseEntity<Void> delete(@PathVariable Long id) {
        documentService.deleteDocument(id);
        return ResponseEntity.noContent().build();
    }
}
