package com.mllab.backend.dto.attempt;

import jakarta.validation.Valid;
import jakarta.validation.constraints.Max;
import jakarta.validation.constraints.Min;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;
import jakarta.validation.constraints.Size;
import java.time.Instant;
import java.util.List;
import java.util.Map;

public final class AttemptDtos {

    private AttemptDtos() {
    }

    public record AnswerSubmission(
            @NotBlank(message = "must not be blank")
            @Size(max = 50, message = "must be at most 50 characters")
            String questionId,
            @Min(value = 0, message = "must be greater than or equal to 0")
            @Max(value = 3, message = "must be less than or equal to 3")
            Integer selectedIndex) {
    }

    public record SubmitAttemptRequest(
            @NotNull(message = "must not be null")
            @Size(max = 50, message = "must contain at most 50 answers")
            @Valid
            List<AnswerSubmission> answers) {
    }

    public record QuestionResult(
            String questionId,
            String difficulty,
            String question,
            List<String> options,
            boolean correct,
            int correctIndex,
            Integer selectedIndex,
            String answer,
            String sourceText) {
    }

    public record AttemptResultResponse(
            Long attemptId,
            Long quizId,
            String quizTitle,
            int totalQuestions,
            int correctCount,
            int wrongCount,
            double scorePct,
            double weightedScore,
            double avgTimeSec,
            Map<String, Object> features,
            String predictedClass,
            Map<String, Double> probabilities,
            double durationSec,
            Instant startedAt,
            Instant submittedAt,
            List<QuestionResult> results) {
    }

    public record AttemptSummary(
            Long attemptId,
            Long quizId,
            String quizTitle,
            String predictedClass,
            double scorePct,
            double weightedScore,
            int correctCount,
            int wrongCount,
            Instant submittedAt) {
    }
}
