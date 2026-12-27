package com.mllab.backend.web;

import com.mllab.backend.dto.attempt.AttemptDtos.AttemptResultResponse;
import com.mllab.backend.dto.attempt.AttemptDtos.AttemptSummary;
import com.mllab.backend.dto.attempt.AttemptDtos.SubmitAttemptRequest;
import com.mllab.backend.security.AuthPrincipal;
import com.mllab.backend.service.AttemptService;
import jakarta.validation.Valid;
import java.util.List;
import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/api/attempts")
public class AttemptController {

    private final AttemptService attemptService;

    public AttemptController(AttemptService attemptService) {
        this.attemptService = attemptService;
    }

    @PostMapping("/{attemptId}/submit")
    public AttemptResultResponse submitAttempt(
            @AuthenticationPrincipal AuthPrincipal principal,
            @PathVariable Long attemptId,
            @Valid @RequestBody SubmitAttemptRequest request) {
        return attemptService.submitAttempt(principal.id(), attemptId, request);
    }

    @GetMapping("/{attemptId}")
    public AttemptResultResponse getAttempt(
            @AuthenticationPrincipal AuthPrincipal principal,
            @PathVariable Long attemptId) {
        return attemptService.getAttempt(principal.id(), attemptId);
    }

    @GetMapping
    public List<AttemptSummary> listAttempts(
            @AuthenticationPrincipal AuthPrincipal principal,
            @RequestParam(name = "quizId", required = false) Long quizId) {
        return attemptService.listAttempts(principal.id(), quizId);
    }
}
