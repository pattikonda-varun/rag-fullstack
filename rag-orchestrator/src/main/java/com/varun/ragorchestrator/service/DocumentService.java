package com.varun.ragorchestrator.service;

import com.varun.ragorchestrator.dto.DocumentResponse;
import com.varun.ragorchestrator.entity.AccessLevel;
import com.varun.ragorchestrator.entity.Document;
import com.varun.ragorchestrator.entity.DocumentStatus;
import com.varun.ragorchestrator.repository.DocumentRepository;
import lombok.RequiredArgsConstructor;
import lombok.extern.slf4j.Slf4j;
import org.springframework.http.HttpStatus;
import org.springframework.stereotype.Service;
import org.springframework.web.multipart.MultipartFile;
import org.springframework.web.server.ResponseStatusException;

import java.io.IOException;
import java.util.List;

/**
 * DocumentService
 * ---------------
 * uploadDocument() is now FAST: it saves a PENDING row and hands the slow
 * work off to DocumentIngestionService.ingestAsync(), then returns
 * immediately. The HTTP response comes back in milliseconds regardless of
 * how long chunking/embedding actually takes — see our earlier walkthrough
 * of the blocking-vs-async request flow.
 *
 * We read the file into a byte[] HERE, on the request thread, before
 * kicking off the async call — this is the fix for the MultipartFile
 * lifetime issue described in DocumentIngestionService/RagClientService.
 */
@Service
@RequiredArgsConstructor
@Slf4j
public class DocumentService {

    private final DocumentRepository documentRepository;
    private final RagClientService ragClientService;
    private final DocumentIngestionService documentIngestionService;

    public DocumentResponse uploadDocument(MultipartFile file, String uploadedBy, AccessLevel accessLevel) {
        if (documentRepository.findByFilename(file.getOriginalFilename()).isPresent()) {
            throw new ResponseStatusException(HttpStatus.CONFLICT, "A document with this filename already exists");
        }

        Document document = Document.builder()
                .filename(file.getOriginalFilename())
                .uploadedBy(uploadedBy)
                .accessLevel(accessLevel)
                .status(DocumentStatus.PENDING)
                .build();
        documentRepository.save(document);

        byte[] fileBytes;
        try {
            // Read the bytes NOW, while the request (and the file's temp
            // storage) is still alive. Once this method returns, that
            // temp storage may be cleaned up.
            fileBytes = file.getBytes();
        } catch (IOException e) {
            document.setStatus(DocumentStatus.FAILED);
            document.setFailureReason("Could not read uploaded file: " + e.getMessage());
            documentRepository.save(document);
            throw new ResponseStatusException(HttpStatus.BAD_REQUEST, "Could not read uploaded file");
        }

        // Fire off the background job and return immediately — this call
        // returns right away because ingestAsync() is @Async; it does NOT
        // wait for ingestion to finish.
        documentIngestionService.ingestAsync(document.getId(), fileBytes, file.getOriginalFilename());

        return new DocumentResponse(document);
    }

    public List<DocumentResponse> listDocuments() {
        return documentRepository.findAll().stream()
                .map(DocumentResponse::new)
                .toList();
    }

    public DocumentResponse getDocument(Long id) {
        Document document = documentRepository.findById(id)
                .orElseThrow(() -> new ResponseStatusException(HttpStatus.NOT_FOUND, "Document not found"));
        return new DocumentResponse(document);
    }

    public void deleteDocument(Long id) {
        Document document = documentRepository.findById(id)
                .orElseThrow(() -> new ResponseStatusException(HttpStatus.NOT_FOUND, "Document not found"));

        ragClientService.deleteDocument(document.getFilename());
        documentRepository.delete(document);
    }
}

