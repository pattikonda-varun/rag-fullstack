package com.varun.ragorchestrator.dto;

import com.varun.ragorchestrator.entity.AccessLevel;
import com.varun.ragorchestrator.entity.Document;
import com.varun.ragorchestrator.entity.DocumentStatus;
import lombok.Getter;

import java.time.Instant;


@Getter
public class DocumentResponse {
    private final Long id;
    private final String filename;
    private final String uploadedBy;
    private final DocumentStatus status;
    private final AccessLevel accessLevel;
    private final String failureReason;
    private final Instant uploadedAt;
    private final Instant indexedAt;

    public DocumentResponse(Document doc) {
        this.id = doc.getId();
        this.filename = doc.getFilename();
        this.uploadedBy = doc.getUploadedBy();
        this.status = doc.getStatus();
        this.accessLevel = doc.getAccessLevel();
        this.failureReason = doc.getFailureReason();
        this.uploadedAt = doc.getUploadedAt();
        this.indexedAt = doc.getIndexedAt();
    }
}
