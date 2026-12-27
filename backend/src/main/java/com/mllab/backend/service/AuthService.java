package com.mllab.backend.service;

import com.mllab.backend.domain.User;
import com.mllab.backend.dto.auth.AuthDtos.AuthResponse;
import com.mllab.backend.dto.auth.AuthDtos.LoginRequest;
import com.mllab.backend.dto.auth.AuthDtos.RegisterRequest;
import com.mllab.backend.dto.auth.AuthDtos.UserDto;
import com.mllab.backend.exception.ApiException;
import com.mllab.backend.repository.UserRepository;
import com.mllab.backend.security.AuthPrincipal;
import com.mllab.backend.security.JwtService;
import java.time.Clock;
import java.time.Instant;
import java.util.Locale;
import java.util.Optional;
import org.springframework.http.HttpStatus;
import org.springframework.security.crypto.password.PasswordEncoder;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class AuthService {

    private final UserRepository userRepository;
    private final PasswordEncoder passwordEncoder;
    private final JwtService jwtService;
    private final Clock clock;
    private final String dummyPasswordHash;

    public AuthService(
            UserRepository userRepository,
            PasswordEncoder passwordEncoder,
            JwtService jwtService,
            Clock clock) {
        this.userRepository = userRepository;
        this.passwordEncoder = passwordEncoder;
        this.jwtService = jwtService;
        this.clock = clock;
        this.dummyPasswordHash = passwordEncoder.encode("timing-guard-not-a-real-password");
    }

    @Transactional
    public AuthResponse register(RegisterRequest request) {
        String username = normalizeUsername(request.username());
        if (userRepository.existsByUsername(username)) {
            throw new ApiException(HttpStatus.CONFLICT, "username_taken", "This username is already taken.");
        }
        String displayName = request.displayName() == null || request.displayName().isBlank()
                ? username
                : request.displayName().trim();
        User user = new User(
                username,
                displayName,
                passwordEncoder.encode(request.password()),
                "STUDENT",
                Instant.now(clock));
        userRepository.save(user);
        return toAuthResponse(user);
    }

    @Transactional(readOnly = true)
    public AuthResponse login(LoginRequest request) {
        String username = normalizeUsername(request.username());
        Optional<User> existing = userRepository.findByUsername(username);
        if (existing.isEmpty()) {
            passwordEncoder.matches(request.password(), dummyPasswordHash);
            throw invalidCredentials();
        }
        User user = existing.get();
        if (!passwordEncoder.matches(request.password(), user.getPasswordHash())) {
            throw invalidCredentials();
        }
        return toAuthResponse(user);
    }

    @Transactional(readOnly = true)
    public UserDto me(AuthPrincipal principal) {
        User user = userRepository.findById(principal.id())
                .orElseThrow(() -> new ApiException(HttpStatus.UNAUTHORIZED, "unauthorized", "Authentication is required."));
        return toDto(user);
    }

    private AuthResponse toAuthResponse(User user) {
        String token = jwtService.generateToken(user);
        return new AuthResponse(token, "Bearer", jwtService.getExpirationSeconds(), toDto(user));
    }

    private UserDto toDto(User user) {
        return new UserDto(user.getId(), user.getUsername(), user.getDisplayName(), user.getRole(), user.getCreatedAt());
    }

    private String normalizeUsername(String username) {
        return username == null ? "" : username.trim().toLowerCase(Locale.ROOT);
    }

    private ApiException invalidCredentials() {
        return new ApiException(HttpStatus.UNAUTHORIZED, "invalid_credentials", "Invalid username or password.");
    }
}
