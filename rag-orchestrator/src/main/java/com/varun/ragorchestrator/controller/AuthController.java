package com.varun.ragorchestrator.controller;

import com.varun.ragorchestrator.dto.AuthResponse;
import com.varun.ragorchestrator.dto.LoginRequest;
import com.varun.ragorchestrator.dto.RegisterRequest;
import com.varun.ragorchestrator.service.AuthService;
import io.swagger.v3.oas.annotations.Operation;
import io.swagger.v3.oas.annotations.security.SecurityRequirements;
import io.swagger.v3.oas.annotations.tags.Tag;
import jakarta.validation.Valid;
import lombok.RequiredArgsConstructor;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.*;


@RestController
@RequestMapping("/api/auth")
@RequiredArgsConstructor
@Tag(name = "Authentication", description = "Register and login endpoints")
public class AuthController {

    private final AuthService authService;

    @PostMapping("/register")
    @SecurityRequirements()
    @Operation(summary = "Create a new account", description = "Registers a user with a role (ADMIN, EMPLOYEE, or VIEWER) and returns a JWT")
    public ResponseEntity<AuthResponse> register(@Valid @RequestBody RegisterRequest request) {
        return ResponseEntity.ok(authService.register(request));
    }

    @PostMapping("/login")
    @SecurityRequirements()
    @Operation(summary = "Log in", description = "Validates credentials and returns a JWT to use in the Authorization header")
    public ResponseEntity<AuthResponse> login(@Valid @RequestBody LoginRequest request) {
        return ResponseEntity.ok(authService.login(request));
    }
}
