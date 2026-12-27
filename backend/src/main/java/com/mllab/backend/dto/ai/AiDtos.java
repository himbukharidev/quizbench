package com.mllab.backend.dto.ai;

import com.fasterxml.jackson.annotation.JsonIgnoreProperties;
import com.fasterxml.jackson.annotation.JsonProperty;
import java.util.List;
import java.util.Map;

public final class AiDtos {

    private AiDtos() {
    }

    @JsonIgnoreProperties(ignoreUnknown = true)
    public record AiQuestion(
            @JsonProperty("question_id") String questionId,
            @JsonProperty("difficulty") String difficulty,
            @JsonProperty("question") String question,
            @JsonProperty("options") List<String> options) {
    }

    @JsonIgnoreProperties(ignoreUnknown = true)
    public record AiAnswerKey(
            @JsonProperty("correct_index") Integer correctIndex,
            @JsonProperty("answer") String answer,
            @JsonProperty("source_text") String sourceText) {
    }

    @JsonIgnoreProperties(ignoreUnknown = true)
    public record AiQuizResponse(
            @JsonProperty("document_id") String documentId,
            @JsonProperty("title") String title,
            @JsonProperty("question_count") Integer questionCount,
            @JsonProperty("difficulty_mix") Map<String, Integer> difficultyMix,
            @JsonProperty("questions") List<AiQuestion> questions,
            @JsonProperty("answer_key") Map<String, AiAnswerKey> answerKey) {
    }

    @JsonIgnoreProperties(ignoreUnknown = true)
    public record AiAnswerItem(
            @JsonProperty("question_id") String questionId,
            @JsonProperty("difficulty") String difficulty,
            @JsonProperty("correct_index") int correctIndex,
            @JsonProperty("selected_index") Integer selectedIndex,
            @JsonProperty("time_sec") double timeSec) {
    }

    @JsonIgnoreProperties(ignoreUnknown = true)
    public record AiAttemptRequest(
            @JsonProperty("answers") List<AiAnswerItem> answers) {
    }

    @JsonIgnoreProperties(ignoreUnknown = true)
    public record AiCareerRequest(
            @JsonProperty("interests") List<String> interests,
            @JsonProperty("skills") List<String> skills,
            @JsonProperty("abilities") List<String> abilities,
            @JsonProperty("subjects") List<String> subjects,
            @JsonProperty("tech_areas") List<String> techAreas,
            @JsonProperty("software_tools") List<String> softwareTools) {
    }

    @JsonIgnoreProperties(ignoreUnknown = true)
    public record AiQuestionResult(
            @JsonProperty("question_id") String questionId,
            @JsonProperty("correct") Boolean correct,
            @JsonProperty("correct_index") Integer correctIndex,
            @JsonProperty("selected_index") Integer selectedIndex) {
    }

    @JsonIgnoreProperties(ignoreUnknown = true)
    public record AiAttemptResponse(
            @JsonProperty("total_questions") Integer totalQuestions,
            @JsonProperty("correct_count") Integer correctCount,
            @JsonProperty("wrong_count") Integer wrongCount,
            @JsonProperty("score_pct") Double scorePct,
            @JsonProperty("weighted_score") Double weightedScore,
            @JsonProperty("avg_time_sec") Double avgTimeSec,
            @JsonProperty("features") Map<String, Object> features,
            @JsonProperty("predicted_class") String predictedClass,
            @JsonProperty("probabilities") Map<String, Double> probabilities,
            @JsonProperty("ouladPredictedClass") String ouladPredictedClass,
            @JsonProperty("ouladProbabilities") Map<String, Double> ouladProbabilities,
            @JsonProperty("results") List<AiQuestionResult> results) {
    }
}
