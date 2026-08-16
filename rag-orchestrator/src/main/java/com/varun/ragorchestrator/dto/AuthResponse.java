package com.varun.ragorchestrator.dto;

import com.varun.ragorchestrator.entity.Role;
import lombok.AllArgsConstructor;
import lombok.Getter;


@Getter
@AllArgsConstructor
public class AuthResponse {
    private String token;
    private String username;
    private Role role;
}
