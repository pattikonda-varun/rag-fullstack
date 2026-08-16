package com.varun.ragorchestrator.repository;

import com.varun.ragorchestrator.entity.AccessLevel;
import com.varun.ragorchestrator.entity.Document;
import com.varun.ragorchestrator.entity.DocumentStatus;
import org.springframework.data.jpa.repository.JpaRepository;

import java.util.List;
import java.util.Optional;

public interface DocumentRepository extends JpaRepository<Document, Long> {
    Optional<Document> findByFilename(String filename);


    List<Document> findByAccessLevelInAndStatus(List<AccessLevel> accessLevels, DocumentStatus status);
}
