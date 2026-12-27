package com.mllab.backend;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.mllab.backend.dto.ai.AiDtos.AiAnswerItem;
import com.mllab.backend.dto.ai.AiDtos.AiAttemptRequest;
import com.mllab.backend.dto.ai.AiDtos.AiAttemptResponse;
import com.mllab.backend.dto.ai.AiDtos.AiCareerRequest;
import com.mllab.backend.dto.ai.AiDtos.AiQuizResponse;
import java.util.List;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

class AiDtosJsonTest {

    private final ObjectMapper objectMapper = new ObjectMapper();

    @Test
    void serializesAttemptRequestInSnakeCase() throws Exception {
        AiAttemptRequest request = new AiAttemptRequest(List.of(
                new AiAnswerItem("Q07", "easy", 2, 1, 14.2),
                new AiAnswerItem("Q08", "hard", 0, null, 0.0)));
        JsonNode json = objectMapper.readTree(objectMapper.writeValueAsString(request));
        JsonNode first = json.get("answers").get(0);
        assertEquals("Q07", first.get("question_id").asText());
        assertEquals("easy", first.get("difficulty").asText());
        assertEquals(2, first.get("correct_index").asInt());
        assertEquals(1, first.get("selected_index").asInt());
        assertEquals(14.2, first.get("time_sec").asDouble(), 1e-9);
        assertTrue(json.get("answers").get(1).get("selected_index").isNull());
        assertFalse(first.has("questionId"));
        assertFalse(first.has("correctIndex"));
        assertFalse(first.has("selectedIndex"));
        assertFalse(first.has("timeSec"));
    }

    @Test
    void deserializesFastApiQuizAndAttemptResponses() throws Exception {
        String quizJson = """
                {"document_id":"uuid-1","title":"Intro","question_count":1,
                 "difficulty_mix":{"hard":0,"medium":0,"easy":1},
                 "questions":[{"question_id":"Q01","difficulty":"easy","question":"A _____ is used.","options":["a","b","c","d"]}],
                 "answer_key":{"Q01":{"correct_index":2,"answer":"c","source_text":"A c is used."}}}
                """;
        AiQuizResponse quiz = objectMapper.readValue(quizJson, AiQuizResponse.class);
        assertEquals("uuid-1", quiz.documentId());
        assertEquals("Intro", quiz.title());
        assertEquals(1, quiz.questionCount());
        assertEquals(2, quiz.answerKey().get("Q01").correctIndex());
        assertEquals("A c is used.", quiz.answerKey().get("Q01").sourceText());
        assertEquals("Q01", quiz.questions().get(0).questionId());

        String attemptJson = """
                {"total_questions":1,"correct_count":1,"wrong_count":0,"score_pct":100.0,"weighted_score":0.3333,
                 "avg_time_sec":12.5,"features":{"score_pct":100.0,"weighted_score":0.3333,"easy_accuracy":1.0,
                 "medium_accuracy":0.0,"hard_accuracy":0.0,"missed_easy":0,"avg_time_sec":12.5},
                 "predicted_class":"Top","probabilities":{"Fail":0.0,"Average":0.1,"Top":0.9},
                 "results":[{"question_id":"Q01","correct":true,"correct_index":2,"selected_index":2}],
                 "unknown_future_field":1}
                """;
        AiAttemptResponse attempt = objectMapper.readValue(attemptJson, AiAttemptResponse.class);
        assertEquals(1, attempt.correctCount());
        assertEquals(100.0, attempt.scorePct());
        assertEquals("Top", attempt.predictedClass());
        assertEquals(0.9, attempt.probabilities().get("Top"));
        assertEquals(2, attempt.results().get(0).correctIndex());
    }

    @Test
    void serializesCareerRequestInSnakeCase() throws Exception {
        AiCareerRequest request = new AiCareerRequest(
                List.of("Investigative", "Conventional"),
                List.of("Programming", "Critical Thinking"),
                List.of("Deductive Reasoning"),
                List.of("Technology & Computing", "Mathematics"),
                List.of("Software Development", "Data, Databases & Analytics"),
                List.of("Python", "Git"));
        JsonNode json = objectMapper.readTree(objectMapper.writeValueAsString(request));
        assertEquals("Investigative", json.get("interests").get(0).asText());
        assertEquals("Programming", json.get("skills").get(0).asText());
        assertEquals("Deductive Reasoning", json.get("abilities").get(0).asText());
        assertEquals("Technology & Computing", json.get("subjects").get(0).asText());
        assertEquals("Mathematics", json.get("subjects").get(1).asText());
        assertEquals("Software Development", json.get("tech_areas").get(0).asText());
        assertEquals("Data, Databases & Analytics", json.get("tech_areas").get(1).asText());
        assertEquals("Python", json.get("software_tools").get(0).asText());
        assertFalse(json.has("techAreas"));
        assertFalse(json.has("softwareTools"));
    }
}
