package com.mllab.backend.security;

public record AuthPrincipal(Long id, String username, String displayName, String role) {
}
