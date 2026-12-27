package com.mllab.backend.dto.quiz;

import java.time.Instant;
import java.util.List;

public final class QuizDtos {

    private QuizDtos() {
    }

    public record PublicQuestion(String questionId, String difficulty, String question, List<String> options) {
    }

    public record DifficultyMix(int hard, int medium, int easy) {
    }

    public record QuizPublicResponse(
            Long id,
            Long documentId,
            String title,
            int questionCount,
            DifficultyMix difficultyMix,
            Instant createdAt,
            List<PublicQuestion> questions) {
    }

    public record QuizSummary(
            Long id,
            Long documentId,
            String title,
            int questionCount,
            DifficultyMix difficultyMix,
            Instant createdAt) {
    }

    public record StartAttemptResponse(
            Long attemptId,
            Long quizId,
            String title,
            int questionCount,
            Instant startedAt,
            List<PublicQuestion> questions) {
    }
}
