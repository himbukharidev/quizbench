package com.mllab.backend;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.mllab.backend.client.AiServiceClient;
import com.mllab.backend.client.AiServiceException;
import com.mllab.backend.dto.ai.AiDtos.AiAnswerItem;
import com.mllab.backend.dto.ai.AiDtos.AiAnswerKey;
import com.mllab.backend.dto.ai.AiDtos.AiAttemptRequest;
import com.mllab.backend.dto.ai.AiDtos.AiAttemptResponse;
import com.mllab.backend.dto.ai.AiDtos.AiQuestion;
import com.mllab.backend.dto.ai.AiDtos.AiQuizResponse;
import com.mllab.backend.service.QuizService;
import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.mockito.ArgumentCaptor;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.context.annotation.Import;
import org.springframework.http.MediaType;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.mock.web.MockMultipartFile;
import org.springframework.test.context.bean.override.mockito.MockitoBean;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.web.servlet.MvcResult;

import static org.hamcrest.Matchers.nullValue;
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertNull;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.ArgumentMatchers.anyString;
import static org.mockito.ArgumentMatchers.eq;
import static org.mockito.ArgumentMatchers.isNull;
import static org.mockito.Mockito.never;
import static org.mockito.Mockito.times;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.when;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.delete;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.multipart;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@SpringBootTest
@AutoConfigureMockMvc
@Import(TestClockConfig.class)
class BackendApiIntegrationTest {

    private static final int[] CORRECT_INDEXES = {1, 2, 3, 0, 1, 2, 3, 1, 2, 0};
    private static final String[] DIFFICULTIES = {"easy", "easy", "easy", "medium", "medium", "medium", "medium", "hard", "hard", "hard"};

    @Autowired
    private MockMvc mockMvc;

    @Autowired
    private ObjectMapper objectMapper;

    @Autowired
    private MutableClock clock;

    @Autowired
    private JdbcTemplate jdbcTemplate;

    @MockitoBean
    private AiServiceClient aiServiceClient;

    @BeforeEach
    void resetState() {
        clock.setInstant(TestClockConfig.INITIAL_TIME);
        jdbcTemplate.execute("DELETE FROM attempt_results");
        jdbcTemplate.execute("DELETE FROM attempts");
        jdbcTemplate.execute("DELETE FROM question_options");
        jdbcTemplate.execute("DELETE FROM questions");
        jdbcTemplate.execute("DELETE FROM quizzes");
        jdbcTemplate.execute("DELETE FROM documents");
        jdbcTemplate.execute("DELETE FROM users");
    }

    @Test
    void authRegisterLoginMeAndErrors() throws Exception {
        String registerBody = "{\"username\":\"Alice\",\"password\":\"password123\",\"displayName\":\"Alice A\"}";

        MvcResult registerResult = mockMvc.perform(post("/api/auth/register")
                        .contentType(MediaType.APPLICATION_JSON)
                        .content(registerBody))
                .andExpect(status().isCreated())
                .andExpect(jsonPath("$.token").isNotEmpty())
                .andExpect(jsonPath("$.tokenType").value("Bearer"))
                .andExpect(jsonPath("$.expiresInSeconds").value(3600))
                .andExpect(jsonPath("$.user.username").value("alice"))
                .andExpect(jsonPath("$.user.displayName").value("Alice A"))
                .andExpect(jsonPath("$.user.role").value("STUDENT"))
                .andReturn();
        String rawRegister = registerResult.getResponse().getContentAsString(StandardCharsets.UTF_8);
        assertFalse(rawRegister.toLowerCase(Locale.ROOT).contains("passwordhash"));
        assertFalse(rawRegister.contains("password123"));
        String token = objectMapper.readTree(rawRegister).get("token").asText();

        mockMvc.perform(post("/api/auth/register")
                        .contentType(MediaType.APPLICATION_JSON)
                        .content(registerBody))
                .andExpect(status().isConflict())
                .andExpect(jsonPath("$.error.code").value("username_taken"))
                .andExpect(jsonPath("$.error.path").value("/api/auth/register"))
                .andExpect(jsonPath("$.error.timestamp").isNotEmpty());

        mockMvc.perform(post("/api/auth/login")
                        .contentType(MediaType.APPLICATION_JSON)
                        .content("{\"username\":\"alice\",\"password\":\"wrongpass1\"}"))
                .andExpect(status().isUnauthorized())
                .andExpect(jsonPath("$.error.code").value("invalid_credentials"));

        mockMvc.perform(post("/api/auth/login")
                        .contentType(MediaType.APPLICATION_JSON)
                        .content("{\"username\":\"ALICE\",\"password\":\"password123\"}"))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.token").isNotEmpty())
                .andExpect(jsonPath("$.user.username").value("alice"));

        mockMvc.perform(get("/api/auth/me").header("Authorization", "Bearer " + token))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.username").value("alice"))
                .andExpect(jsonPath("$.displayName").value("Alice A"));

        mockMvc.perform(get("/api/auth/me"))
                .andExpect(status().isUnauthorized())
                .andExpect(jsonPath("$.error.code").value("unauthorized"))
                .andExpect(jsonPath("$.error.path").value("/api/auth/me"))
                .andExpect(jsonPath("$.error.timestamp").isNotEmpty());

        mockMvc.perform(get("/api/auth/me").header("Authorization", "Bearer not-a-token"))
                .andExpect(status().isUnauthorized())
                .andExpect(jsonPath("$.error.code").value("unauthorized"));

        mockMvc.perform(post("/api/auth/register")
                        .contentType(MediaType.APPLICATION_JSON)
                        .content("{\"username\":\"ab\",\"password\":\"short\"}"))
                .andExpect(status().isUnprocessableEntity())
                .andExpect(jsonPath("$.error.code").value("validation_error"))
                .andExpect(jsonPath("$.error.details").isArray());
    }

    @Test
    void uploadQuizStoresAnswerKeyAndNeverLeaksIt() throws Exception {
        String token = registerUser("bob");
        when(aiServiceClient.generateQuiz(anyString(), any(byte[].class), anyString(), isNull()))
                .thenReturn(sampleAiQuiz());

        MockMultipartFile file = new MockMultipartFile("file", "linear.md", "text/markdown",
                "# Linear Regression\ncontent".getBytes(StandardCharsets.UTF_8));
        MvcResult result = mockMvc.perform(multipart("/api/documents/quiz")
                        .file(file)
                        .header("Authorization", "Bearer " + token))
                .andExpect(status().isCreated())
                .andExpect(jsonPath("$.id").isNumber())
                .andExpect(jsonPath("$.documentId").isNumber())
                .andExpect(jsonPath("$.title").value("Linear Regression"))
                .andExpect(jsonPath("$.questionCount").value(10))
                .andExpect(jsonPath("$.difficultyMix.hard").value(3))
                .andExpect(jsonPath("$.difficultyMix.medium").value(4))
                .andExpect(jsonPath("$.difficultyMix.easy").value(3))
                .andExpect(jsonPath("$.questions.length()").value(10))
                .andExpect(jsonPath("$.questions[0].questionId").value("Q01"))
                .andExpect(jsonPath("$.questions[0].difficulty").value("easy"))
                .andExpect(jsonPath("$.questions[0].question").value("Question 1 uses _____ here."))
                .andExpect(jsonPath("$.questions[0].options.length()").value(4))
                .andReturn();
        String raw = result.getResponse().getContentAsString(StandardCharsets.UTF_8);
        assertNoAnswerLeak(raw);
        long quizId = objectMapper.readTree(raw).get("id").asLong();

        assertEquals(1, jdbcTemplate.queryForObject("SELECT COUNT(*) FROM quizzes", Integer.class));
        assertEquals(10, jdbcTemplate.queryForObject("SELECT COUNT(*) FROM questions", Integer.class));
        assertEquals(40, jdbcTemplate.queryForObject("SELECT COUNT(*) FROM question_options", Integer.class));
        assertEquals(2, jdbcTemplate.queryForObject("SELECT correct_index FROM questions WHERE question_code = 'Q02'", Integer.class));

        mockMvc.perform(get("/api/quizzes").header("Authorization", "Bearer " + token))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.length()").value(1))
                .andExpect(jsonPath("$[0].id").value(quizId))
                .andExpect(jsonPath("$[0].questionCount").value(10))
                .andExpect(jsonPath("$[0].difficultyMix.easy").value(3));

        mockMvc.perform(get("/api/quizzes/" + quizId).header("Authorization", "Bearer " + token))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.questions.length()").value(10))
                .andExpect(jsonPath("$.answerKey").doesNotExist())
                .andExpect(jsonPath("$.questions[0].answerKey").doesNotExist());

        String otherToken = registerUser("carol");
        mockMvc.perform(get("/api/quizzes/" + quizId).header("Authorization", "Bearer " + otherToken))
                .andExpect(status().isNotFound())
                .andExpect(jsonPath("$.error.code").value("quiz_not_found"));
        mockMvc.perform(post("/api/quizzes/" + quizId + "/attempts").header("Authorization", "Bearer " + otherToken))
                .andExpect(status().isNotFound())
                .andExpect(jsonPath("$.error.code").value("quiz_not_found"));

        verify(aiServiceClient).generateQuiz(eq("linear.md"), any(byte[].class), eq("text/markdown"), isNull());
    }

    @Test
    void uploadValidationAndAiErrorsAreMapped() throws Exception {
        String token = registerUser("dave");

        MockMultipartFile empty = new MockMultipartFile("file", "empty.md", "text/markdown", new byte[0]);
        mockMvc.perform(multipart("/api/documents/quiz").file(empty).header("Authorization", "Bearer " + token))
                .andExpect(status().isUnprocessableEntity())
                .andExpect(jsonPath("$.error.code").value("invalid_document"));

        MockMultipartFile oversized = new MockMultipartFile("file", "big.md", "text/markdown",
                new byte[(int) QuizService.MAX_FILE_BYTES + 1]);
        mockMvc.perform(multipart("/api/documents/quiz").file(oversized).header("Authorization", "Bearer " + token))
                .andExpect(status().isPayloadTooLarge())
                .andExpect(jsonPath("$.error.code").value("file_too_large"));
        verifyNoInteractions(aiServiceClient);

        MockMultipartFile virus = new MockMultipartFile("file", "virus.exe", "application/octet-stream", "MZ".getBytes(StandardCharsets.UTF_8));
        when(aiServiceClient.generateQuiz(anyString(), any(byte[].class), anyString(), isNull()))
                .thenThrow(new AiServiceException(415, "unsupported_file_type", "Unsupported file type."));
        mockMvc.perform(multipart("/api/documents/quiz").file(virus).header("Authorization", "Bearer " + token))
                .andExpect(status().isUnsupportedMediaType())
                .andExpect(jsonPath("$.error.code").value("unsupported_file_type"));

        when(aiServiceClient.generateQuiz(anyString(), any(byte[].class), anyString(), isNull()))
                .thenThrow(AiServiceException.unreachable());
        mockMvc.perform(multipart("/api/documents/quiz").file(virus).header("Authorization", "Bearer " + token))
                .andExpect(status().isServiceUnavailable())
                .andExpect(jsonPath("$.error.code").value("ai_service_unavailable"));

        when(aiServiceClient.generateQuiz(anyString(), any(byte[].class), anyString(), isNull()))
                .thenThrow(new AiServiceException(401, "http_error", "Invalid or missing API key."));
        mockMvc.perform(multipart("/api/documents/quiz").file(virus).header("Authorization", "Bearer " + token))
                .andExpect(status().isBadGateway())
                .andExpect(jsonPath("$.error.code").value("ai_service_auth_error"));

        mockMvc.perform(multipart("/api/documents/quiz").file(virus))
                .andExpect(status().isUnauthorized());

        String token2 = registerUser("erin");
        mockMvc.perform(multipart("/api/documents/quiz")
                        .file(virus)
                        .param("seed", "-1")
                        .header("Authorization", "Bearer " + token2))
                .andExpect(status().isUnprocessableEntity())
                .andExpect(jsonPath("$.error.code").value("validation_error"))
                .andExpect(jsonPath("$.error.details[0].field").value("seed"));

        when(aiServiceClient.generateQuiz(anyString(), any(byte[].class), anyString(), isNull()))
                .thenReturn(new AiQuizResponse("doc", "Title", 0, Map.of(), List.of(), Map.of()));
        MockMultipartFile over = new MockMultipartFile("file", "ok.md", "text/markdown", "# Ok\ncontent".getBytes(StandardCharsets.UTF_8));
        mockMvc.perform(multipart("/api/documents/quiz").file(over).header("Authorization", "Bearer " + token2))
                .andExpect(status().isBadGateway())
                .andExpect(jsonPath("$.error.code").value("ai_service_error"));
    }

    @Test
    void attemptLifecycleUsesStoredKeyAndServerSideTiming() throws Exception {
        String token = registerUser("frank");
        when(aiServiceClient.generateQuiz(anyString(), any(byte[].class), anyString(), isNull()))
                .thenReturn(sampleAiQuiz());
        JsonNode quiz = uploadQuiz(token, "linear.md", "# Linear Regression\ncontent".getBytes(StandardCharsets.UTF_8), "text/markdown");
        long quizId = quiz.get("id").asLong();

        MvcResult startResult = mockMvc.perform(post("/api/quizzes/" + quizId + "/attempts")
                        .header("Authorization", "Bearer " + token))
                .andExpect(status().isCreated())
                .andExpect(jsonPath("$.attemptId").isNumber())
                .andExpect(jsonPath("$.quizId").value(quizId))
                .andExpect(jsonPath("$.questionCount").value(10))
                .andExpect(jsonPath("$.startedAt").value("2026-01-01T10:00:00Z"))
                .andExpect(jsonPath("$.questions.length()").value(10))
                .andReturn();
        String startRaw = startResult.getResponse().getContentAsString(StandardCharsets.UTF_8);
        assertNoAnswerLeak(startRaw);
        long attemptId = objectMapper.readTree(startRaw).get("attemptId").asLong();

        mockMvc.perform(get("/api/attempts/" + attemptId).header("Authorization", "Bearer " + token))
                .andExpect(status().isConflict())
                .andExpect(jsonPath("$.error.code").value("attempt_in_progress"));

        clock.advanceSeconds(150);

        List<Map<String, Object>> answers = new ArrayList<>();
        for (int i = 0; i < 9; i++) {
            Integer selected;
            if (i < 5) {
                selected = CORRECT_INDEXES[i];
            } else if (i == 8) {
                selected = null;
            } else {
                selected = (CORRECT_INDEXES[i] + 1) % 4;
            }
            Map<String, Object> item = new LinkedHashMap<>();
            item.put("questionId", String.format("Q%02d", i + 1));
            item.put("selectedIndex", selected);
            answers.add(item);
        }
        String requestBody = objectMapper.writeValueAsString(Map.of("answers", answers));

        when(aiServiceClient.gradeAttempt(any(AiAttemptRequest.class))).thenReturn(sampleAiAttemptResponse());

        mockMvc.perform(post("/api/attempts/" + attemptId + "/submit")
                        .header("Authorization", "Bearer " + token)
                        .contentType(MediaType.APPLICATION_JSON)
                        .content(requestBody))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.attemptId").value(attemptId))
                .andExpect(jsonPath("$.quizId").value(quizId))
                .andExpect(jsonPath("$.quizTitle").value("Linear Regression"))
                .andExpect(jsonPath("$.totalQuestions").value(10))
                .andExpect(jsonPath("$.correctCount").value(5))
                .andExpect(jsonPath("$.wrongCount").value(5))
                .andExpect(jsonPath("$.scorePct").value(50.0))
                .andExpect(jsonPath("$.weightedScore").value(0.35))
                .andExpect(jsonPath("$.avgTimeSec").value(15.0))
                .andExpect(jsonPath("$['features']['score_pct']").value(50.0))
                .andExpect(jsonPath("$['features']['avg_time_sec']").value(15.0))
                .andExpect(jsonPath("$.predictedClass").value("Average"))
                .andExpect(jsonPath("$['probabilities']['Average']").value(0.8))
                .andExpect(jsonPath("$.durationSec").value(150.0))
                .andExpect(jsonPath("$.startedAt").value("2026-01-01T10:00:00Z"))
                .andExpect(jsonPath("$.submittedAt").value("2026-01-01T10:02:30Z"))
                .andExpect(jsonPath("$.results.length()").value(10))
                .andExpect(jsonPath("$.results[0].questionId").value("Q01"))
                .andExpect(jsonPath("$.results[0].correct").value(true))
                .andExpect(jsonPath("$.results[0].selectedIndex").value(1))
                .andExpect(jsonPath("$.results[0].correctIndex").value(1))
                .andExpect(jsonPath("$.results[0].answer").value("optB0"))
                .andExpect(jsonPath("$.results[0].sourceText").value("Source sentence 1."))
                .andExpect(jsonPath("$.results[8].questionId").value("Q09"))
                .andExpect(jsonPath("$.results[8].selectedIndex").value(nullValue()))
                .andExpect(jsonPath("$.results[8].correct").value(false))
                .andExpect(jsonPath("$.results[9].questionId").value("Q10"))
                .andExpect(jsonPath("$.results[9].selectedIndex").value(nullValue()))
                .andExpect(jsonPath("$.results[9].correct").value(false));

        ArgumentCaptor<AiAttemptRequest> captor = ArgumentCaptor.forClass(AiAttemptRequest.class);
        verify(aiServiceClient).gradeAttempt(captor.capture());
        List<AiAnswerItem> sent = captor.getValue().answers();
        assertEquals(10, sent.size());
        for (int i = 0; i < 10; i++) {
            AiAnswerItem item = sent.get(i);
            assertEquals(String.format("Q%02d", i + 1), item.questionId());
            assertEquals(CORRECT_INDEXES[i], item.correctIndex());
            assertEquals(DIFFICULTIES[i], item.difficulty());
            assertEquals(15.0, item.timeSec(), 0.0001);
        }
        assertEquals(Integer.valueOf(CORRECT_INDEXES[0]), sent.get(0).selectedIndex());
        assertEquals(Integer.valueOf((CORRECT_INDEXES[5] + 1) % 4), sent.get(5).selectedIndex());
        assertNull(sent.get(8).selectedIndex());
        assertNull(sent.get(9).selectedIndex());

        assertEquals("SUBMITTED", jdbcTemplate.queryForObject("SELECT status FROM attempts WHERE id = ?", String.class, attemptId));
        assertEquals(10, jdbcTemplate.queryForObject("SELECT COUNT(*) FROM attempt_results WHERE attempt_id = ?", Integer.class, attemptId));
        assertEquals("Average", jdbcTemplate.queryForObject("SELECT predicted_class FROM attempts WHERE id = ?", String.class, attemptId));

        mockMvc.perform(get("/api/attempts/" + attemptId).header("Authorization", "Bearer " + token))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.predictedClass").value("Average"))
                .andExpect(jsonPath("$.results.length()").value(10))
                .andExpect(jsonPath("$.results[5].correct").value(false))
                .andExpect(jsonPath("$.results[5].selectedIndex").value((CORRECT_INDEXES[5] + 1) % 4));

        mockMvc.perform(get("/api/attempts").header("Authorization", "Bearer " + token))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.length()").value(1))
                .andExpect(jsonPath("$[0].attemptId").value(attemptId))
                .andExpect(jsonPath("$[0].predictedClass").value("Average"));

        mockMvc.perform(get("/api/attempts").param("quizId", String.valueOf(quizId)).header("Authorization", "Bearer " + token))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.length()").value(1));

        mockMvc.perform(get("/api/attempts").param("quizId", "999999").header("Authorization", "Bearer " + token))
                .andExpect(status().isNotFound())
                .andExpect(jsonPath("$.error.code").value("quiz_not_found"));

        String otherToken = registerUser("grace");
        mockMvc.perform(get("/api/attempts").header("Authorization", "Bearer " + otherToken))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.length()").value(0));
        mockMvc.perform(get("/api/attempts/" + attemptId).header("Authorization", "Bearer " + otherToken))
                .andExpect(status().isNotFound())
                .andExpect(jsonPath("$.error.code").value("attempt_not_found"));
        mockMvc.perform(post("/api/attempts/" + attemptId + "/submit")
                        .header("Authorization", "Bearer " + otherToken)
                        .contentType(MediaType.APPLICATION_JSON)
                        .content(requestBody))
                .andExpect(status().isNotFound());

        mockMvc.perform(post("/api/attempts/" + attemptId + "/submit")
                        .header("Authorization", "Bearer " + token)
                        .contentType(MediaType.APPLICATION_JSON)
                        .content(requestBody))
                .andExpect(status().isConflict())
                .andExpect(jsonPath("$.error.code").value("attempt_already_submitted"));
        verify(aiServiceClient, times(1)).gradeAttempt(any());
    }

    @Test
    void submitValidationAndAiFailureKeepAttemptRetryable() throws Exception {
        String token = registerUser("heidi");
        when(aiServiceClient.generateQuiz(anyString(), any(byte[].class), anyString(), isNull()))
                .thenReturn(sampleAiQuiz());
        JsonNode quiz = uploadQuiz(token, "linear.md", "# Linear Regression\ncontent".getBytes(StandardCharsets.UTF_8), "text/markdown");
        long quizId = quiz.get("id").asLong();
        JsonNode started = objectMapper.readTree(mockMvc.perform(post("/api/quizzes/" + quizId + "/attempts")
                        .header("Authorization", "Bearer " + token))
                .andExpect(status().isCreated())
                .andReturn().getResponse().getContentAsString(StandardCharsets.UTF_8));
        long attemptId = started.get("attemptId").asLong();
        clock.advanceSeconds(20);

        mockMvc.perform(post("/api/attempts/" + attemptId + "/submit")
                        .header("Authorization", "Bearer " + token)
                        .contentType(MediaType.APPLICATION_JSON)
                        .content("{\"answers\":[{\"questionId\":\"Q01\",\"selectedIndex\":4}]}"))
                .andExpect(status().isUnprocessableEntity())
                .andExpect(jsonPath("$.error.code").value("validation_error"));

        mockMvc.perform(post("/api/attempts/" + attemptId + "/submit")
                        .header("Authorization", "Bearer " + token)
                        .contentType(MediaType.APPLICATION_JSON)
                        .content("{\"answers\":[{\"questionId\":\"QX\",\"selectedIndex\":1}]}"))
                .andExpect(status().isUnprocessableEntity())
                .andExpect(jsonPath("$.error.code").value("validation_error"))
                .andExpect(jsonPath("$.error.details[0].type").value("unknown_question"));

        mockMvc.perform(post("/api/attempts/" + attemptId + "/submit")
                        .header("Authorization", "Bearer " + token)
                        .contentType(MediaType.APPLICATION_JSON)
                        .content("{\"answers\":[{\"questionId\":\"Q01\",\"selectedIndex\":1},{\"questionId\":\"Q01\",\"selectedIndex\":2}]}"))
                .andExpect(status().isUnprocessableEntity())
                .andExpect(jsonPath("$.error.details[0].type").value("duplicate_question"));

        mockMvc.perform(post("/api/attempts/" + attemptId + "/submit")
                        .header("Authorization", "Bearer " + token)
                        .contentType(MediaType.APPLICATION_JSON)
                        .content("{\"answers\":[{\"questionId\":\"Q01\",\"selectedIndex\":1},{\"questionId\":\"Q02\",\"selectedIndex\":\"abc\"}]}"))
                .andExpect(status().isUnprocessableEntity())
                .andExpect(jsonPath("$.error.code").value("validation_error"));

        mockMvc.perform(post("/api/attempts/" + attemptId + "/submit")
                        .header("Authorization", "Bearer " + token)
                        .contentType(MediaType.APPLICATION_JSON)
                        .content("{\"answers\":\"oops\"}"))
                .andExpect(status().isUnprocessableEntity())
                .andExpect(jsonPath("$.error.code").value("validation_error"));

        verify(aiServiceClient, never()).gradeAttempt(any());
        assertEquals("IN_PROGRESS", jdbcTemplate.queryForObject("SELECT status FROM attempts WHERE id = ?", String.class, attemptId));

        when(aiServiceClient.gradeAttempt(any(AiAttemptRequest.class)))
                .thenThrow(new AiServiceException(503, "model_not_loaded", "The prediction model is not loaded."));
        mockMvc.perform(post("/api/attempts/" + attemptId + "/submit")
                        .header("Authorization", "Bearer " + token)
                        .contentType(MediaType.APPLICATION_JSON)
                        .content("{\"answers\":[{\"questionId\":\"Q01\",\"selectedIndex\":1}]}"))
                .andExpect(status().isServiceUnavailable())
                .andExpect(jsonPath("$.error.code").value("model_not_loaded"));

        assertEquals("IN_PROGRESS", jdbcTemplate.queryForObject("SELECT status FROM attempts WHERE id = ?", String.class, attemptId));
        assertEquals(0, jdbcTemplate.queryForObject("SELECT COUNT(*) FROM attempt_results WHERE attempt_id = ?", Integer.class, attemptId));

        when(aiServiceClient.gradeAttempt(any(AiAttemptRequest.class))).thenReturn(sampleAiAttemptResponse());
        mockMvc.perform(post("/api/attempts/" + attemptId + "/submit")
                        .header("Authorization", "Bearer " + token)
                        .contentType(MediaType.APPLICATION_JSON)
                        .content("{\"answers\":[{\"questionId\":\"Q01\",\"selectedIndex\":1}]}"))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.predictedClass").value("Average"))
                .andExpect(jsonPath("$.results[0].correct").value(true))
                .andExpect(jsonPath("$.results[1].selectedIndex").value(nullValue()));
    }

    @Test
    void submitWithEmptyAnswersIsAllowedAndMarksAllUnanswered() throws Exception {
        String token = registerUser("karl");
        when(aiServiceClient.generateQuiz(anyString(), any(byte[].class), anyString(), isNull()))
                .thenReturn(sampleAiQuiz());
        JsonNode quiz = uploadQuiz(token, "linear.md", "# Linear Regression\ncontent".getBytes(StandardCharsets.UTF_8), "text/markdown");
        long quizId = quiz.get("id").asLong();
        JsonNode started = objectMapper.readTree(mockMvc.perform(post("/api/quizzes/" + quizId + "/attempts")
                        .header("Authorization", "Bearer " + token))
                .andExpect(status().isCreated())
                .andReturn().getResponse().getContentAsString(StandardCharsets.UTF_8));
        long attemptId = started.get("attemptId").asLong();

        when(aiServiceClient.gradeAttempt(any(AiAttemptRequest.class))).thenReturn(sampleAiAttemptResponse());
        mockMvc.perform(post("/api/attempts/" + attemptId + "/submit")
                        .header("Authorization", "Bearer " + token)
                        .contentType(MediaType.APPLICATION_JSON)
                        .content("{\"answers\":[]}"))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.results.length()").value(10))
                .andExpect(jsonPath("$.results[0].selectedIndex").value(nullValue()))
                .andExpect(jsonPath("$.results[0].correct").value(false));

        ArgumentCaptor<AiAttemptRequest> captor = ArgumentCaptor.forClass(AiAttemptRequest.class);
        verify(aiServiceClient).gradeAttempt(captor.capture());
        assertEquals(10, captor.getValue().answers().size());
        captor.getValue().answers().forEach(item -> assertNull(item.selectedIndex()));
    }

    @Test
    void systemEndpointsAndRoutingErrors() throws Exception {
        when(aiServiceClient.health()).thenReturn(Map.of("status", "ok", "model_loaded", true, "model_name", "neural_network"));
        mockMvc.perform(get("/api/system/health"))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.status").value("ok"))
                .andExpect(jsonPath("$.ai_service_reachable").value(true))
                .andExpect(jsonPath("$.ai.model_loaded").value(true));

        when(aiServiceClient.health()).thenThrow(AiServiceException.unreachable());
        mockMvc.perform(get("/api/system/health"))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.status").value("degraded"))
                .andExpect(jsonPath("$.ai_service_reachable").value(false));

        when(aiServiceClient.modelInfo()).thenReturn(Map.of("hidden_layers", List.of(64, 32, 16, 8), "parameter_count", 3283));
        mockMvc.perform(get("/api/system/model-info"))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.hidden_layers.length()").value(4))
                .andExpect(jsonPath("$.parameter_count").value(3283));

        when(aiServiceClient.modelInfo()).thenThrow(AiServiceException.unreachable());
        mockMvc.perform(get("/api/system/model-info"))
                .andExpect(status().isServiceUnavailable())
                .andExpect(jsonPath("$.error.code").value("ai_service_unavailable"));

        String token = registerUser("ivan");
        mockMvc.perform(get("/api/does-not-exist").header("Authorization", "Bearer " + token))
                .andExpect(status().isNotFound())
                .andExpect(jsonPath("$.error.code").value("http_error"));
        mockMvc.perform(get("/api/does-not-exist"))
                .andExpect(status().isUnauthorized())
                .andExpect(jsonPath("$.error.code").value("unauthorized"));
        mockMvc.perform(delete("/api/quizzes").header("Authorization", "Bearer " + token))
                .andExpect(status().isMethodNotAllowed())
                .andExpect(jsonPath("$.error.code").value("http_error"));
    }

    @Test
    void uploadForwardsSeedParameter() throws Exception {
        String token = registerUser("judy");
        when(aiServiceClient.generateQuiz(anyString(), any(byte[].class), anyString(), eq(7)))
                .thenReturn(sampleAiQuiz());
        MockMultipartFile file = new MockMultipartFile("file", "linear.md", "text/markdown",
                "# Linear Regression\ncontent".getBytes(StandardCharsets.UTF_8));
        mockMvc.perform(multipart("/api/documents/quiz")
                        .file(file)
                        .param("seed", "7")
                        .header("Authorization", "Bearer " + token))
                .andExpect(status().isCreated());
        verify(aiServiceClient).generateQuiz(eq("linear.md"), any(byte[].class), eq("text/markdown"), eq(7));
        assertEquals(7, jdbcTemplate.queryForObject("SELECT seed FROM quizzes", Integer.class));
    }

    private String registerUser(String username) throws Exception {
        String body = objectMapper.writeValueAsString(Map.of(
                "username", username,
                "password", "password123",
                "displayName", username + " User"));
        MvcResult result = mockMvc.perform(post("/api/auth/register")
                        .contentType(MediaType.APPLICATION_JSON)
                        .content(body))
                .andExpect(status().isCreated())
                .andReturn();
        return objectMapper.readTree(result.getResponse().getContentAsString(StandardCharsets.UTF_8))
                .get("token").asText();
    }

    private JsonNode uploadQuiz(String token, String filename, byte[] content, String contentType) throws Exception {
        MockMultipartFile file = new MockMultipartFile("file", filename, contentType, content);
        MvcResult result = mockMvc.perform(multipart("/api/documents/quiz")
                        .file(file)
                        .header("Authorization", "Bearer " + token))
                .andExpect(status().isCreated())
                .andReturn();
        return objectMapper.readTree(result.getResponse().getContentAsString(StandardCharsets.UTF_8));
    }

    private void assertNoAnswerLeak(String raw) {
        String lower = raw.toLowerCase(Locale.ROOT);
        for (String forbidden : List.of(
                "\"answer_key\"",
                "\"answerkey\"",
                "\"correct_index\"",
                "\"correctindex\"",
                "\"source_text\"",
                "\"sourcetext\"",
                "\"answer\"")) {
            assertFalse(lower.contains(forbidden), "Response leaked forbidden field " + forbidden + ": " + raw);
        }
    }

    private AiQuizResponse sampleAiQuiz() {
        List<AiQuestion> questions = new ArrayList<>();
        Map<String, AiAnswerKey> keys = new LinkedHashMap<>();
        for (int i = 0; i < 10; i++) {
            String code = String.format("Q%02d", i + 1);
            String answer = "opt" + (char) ('A' + CORRECT_INDEXES[i]) + i;
            questions.add(new AiQuestion(
                    code,
                    DIFFICULTIES[i],
                    "Question " + (i + 1) + " uses _____ here.",
                    List.of("optA" + i, "optB" + i, "optC" + i, "optD" + i)));
            keys.put(code, new AiAnswerKey(CORRECT_INDEXES[i], answer, "Source sentence " + (i + 1) + "."));
        }
        return new AiQuizResponse(
                "doc-uuid-1",
                "Linear Regression",
                10,
                Map.of("hard", 3, "medium", 4, "easy", 3),
                questions,
                keys);
    }

    private AiAttemptResponse sampleAiAttemptResponse() {
        Map<String, Object> features = new LinkedHashMap<>();
        features.put("score_pct", 50.0);
        features.put("weighted_score", 0.35);
        features.put("easy_accuracy", 1.0);
        features.put("medium_accuracy", 0.5);
        features.put("hard_accuracy", 0.0);
        features.put("missed_easy", 0);
        features.put("avg_time_sec", 15.0);
        Map<String, Double> probabilities = new LinkedHashMap<>();
        probabilities.put("Fail", 0.1);
        probabilities.put("Average", 0.8);
        probabilities.put("Top", 0.1);
        return new AiAttemptResponse(10, 5, 5, 50.0, 0.35, 15.0, features, "Average", probabilities, null, null, List.of());
    }
}
