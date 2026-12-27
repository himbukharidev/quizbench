package com.mllab.backend.dto.auth;

import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.Pattern;
import jakarta.validation.constraints.Size;
import java.time.Instant;

public final class AuthDtos {

    private AuthDtos() {
    }

    public record RegisterRequest(
            @NotBlank(message = "must not be blank")
            @Size(min = 3, max = 30, message = "must be between 3 and 30 characters")
            @Pattern(regexp = "^[A-Za-z0-9_.-]+$", message = "must contain only letters, digits, dot, underscore or hyphen")
            String username,
            @NotBlank(message = "must not be blank")
            @Size(min = 8, max = 100, message = "must be between 8 and 100 characters")
            String password,
            @Size(max = 100, message = "must be at most 100 characters")
            String displayName) {
    }

    public record LoginRequest(
            @NotBlank(message = "must not be blank")
            @Size(max = 30, message = "must be at most 30 characters")
            String username,
            @NotBlank(message = "must not be blank")
            @Size(max = 100, message = "must be at most 100 characters")
            String password) {
    }

    public record UserDto(Long id, String username, String displayName, String role, Instant createdAt) {
    }

    public record AuthResponse(String token, String tokenType, long expiresInSeconds, UserDto user) {
    }
}
