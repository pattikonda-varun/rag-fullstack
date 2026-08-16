package com.varun.ragorchestrator.controller;

import com.varun.ragorchestrator.dto.QueryRequest;
import com.varun.ragorchestrator.service.QueryService;
import io.swagger.v3.oas.annotations.Operation;
import io.swagger.v3.oas.annotations.tags.Tag;
import jakarta.validation.Valid;
import lombok.RequiredArgsConstructor;
import org.springframework.http.ResponseEntity;
import org.springframework.security.core.Authentication;
import org.springframework.security.core.GrantedAuthority;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

import java.util.Map;


@RestController
@RequestMapping("/api/query")
@RequiredArgsConstructor
@Tag(name = "Query", description = "Ask questions against the indexed documents")
public class QueryController {

    private final QueryService queryService;

    @PostMapping
    @Operation(summary = "Ask a question", description = "Returns a grounded answer with citations and confidence, filtered to documents this user's role can access.")
    public ResponseEntity<Map<String, Object>> query(
            @Valid @RequestBody QueryRequest request,
            Authentication authentication
    ) {
        String username = authentication.getName();
        String role = extractRole(authentication);

        Map<String, Object> response = queryService.query(request.getQuestion(), username, role);
        return ResponseEntity.ok(response);
    }

    /**
     * Authorities are stored as "ROLE_ADMIN", "ROLE_EMPLOYEE", etc. (see
     * UserDetailsServiceImpl) — this strips the "ROLE_" prefix to get back
     * the plain role name QueryService expects.
     */
    private String extractRole(Authentication authentication) {
        return authentication.getAuthorities().stream()
                .map(GrantedAuthority::getAuthority)
                .findFirst()
                .map(auth -> auth.replace("ROLE_", ""))
                .orElse("VIEWER");
    }
}
