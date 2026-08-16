package com.varun.ragorchestrator.repository;

import com.varun.ragorchestrator.entity.QueryLog;
import org.springframework.data.jpa.repository.JpaRepository;

public interface QueryLogRepository extends JpaRepository<QueryLog, Long> {
}
