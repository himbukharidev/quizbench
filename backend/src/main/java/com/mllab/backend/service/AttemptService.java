package com.mllab.backend.service;

import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.core.type.TypeReference;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.mllab.backend.client.AiServiceClient;
import com.mllab.backend.domain.AnswerKey;
import com.mllab.backend.domain.Attempt;
import com.mllab.backend.domain.AttemptResult;
import com.mllab.backend.domain.AttemptStatus;
import com.mllab.backend.domain.Question;
import com.mllab.backend.domain.Quiz;
import com.mllab.backend.dto.ai.AiDtos.AiAnswerItem;
import com.mllab.backend.dto.ai.AiDtos.AiAttemptRequest;
import com.mllab.backend.dto.ai.AiDtos.AiAttemptResponse;
import com.mllab.backend.dto.attempt.AttemptDtos.AnswerSubmission;
import com.mllab.backend.dto.attempt.AttemptDtos.AttemptResultResponse;
import com.mllab.backend.dto.attempt.AttemptDtos.AttemptSummary;
import com.mllab.backend.dto.attempt.AttemptDtos.QuestionResult;
import com.mllab.backend.dto.attempt.AttemptDtos.SubmitAttemptRequest;
import com.mllab.backend.dto.error.ErrorResponse.FieldViolation;
import com.mllab.backend.dto.quiz.QuizDtos.PublicQuestion;
import com.mllab.backend.dto.quiz.QuizDtos.StartAttemptResponse;
import com.mllab.backend.exception.ApiException;
import com.mllab.backend.repository.AttemptRepository;
import com.mllab.backend.repository.QuizRepository;
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.HashMap;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import org.springframework.http.HttpStatus;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.transaction.support.TransactionTemplate;

@Service
public class AttemptService {

    private static final double MAX_TIME_PER_QUESTION_SEC = 3600.0;

    private final AttemptRepository attemptRepository;
    private final QuizRepository quizRepository;
    private final AiServiceClient aiServiceClient;
    private final TransactionTemplate transactionTemplate;
    private final ObjectMapper objectMapper;
    private final Clock clock;

    public AttemptService(
            AttemptRepository attemptRepository,
            QuizRepository quizRepository,
            AiServiceClient aiServiceClient,
            TransactionTemplate transactionTemplate,
            ObjectMapper objectMapper,
            Clock clock) {
        this.attemptRepository = attemptRepository;
        this.quizRepository = quizRepository;
        this.aiServiceClient = aiServiceClient;
        this.transactionTemplate = transactionTemplate;
        this.objectMapper = objectMapper;
        this.clock = clock;
    }

    @Transactional
    public StartAttemptResponse startAttempt(Long userId, Long quizId) {
        Quiz quiz = quizRepository.findByIdAndOwnerId(quizId, userId)
                .orElseThrow(AttemptService::quizNotFound);
        List<Question> questions = quiz.getQuestions();
        if (questions.isEmpty()) {
            throw new ApiException(HttpStatus.CONFLICT, "quiz_empty", "This quiz has no questions.");
        }
        Attempt attempt = new Attempt();
        attempt.setQuiz(quiz);
        attempt.setOwner(quiz.getOwner());
        attempt.setStatus(AttemptStatus.IN_PROGRESS);
        attempt.setStartedAt(Instant.now(clock));
        attemptRepository.save(attempt);
        List<PublicQuestion> publicQuestions = questions.stream()
                .map(AttemptService::toPublicQuestion)
                .toList();
        return new StartAttemptResponse(
                attempt.getId(),
                quiz.getId(),
                quiz.getTitle(),
                questions.size(),
                attempt.getStartedAt(),
                publicQuestions);
    }

    public AttemptResultResponse submitAttempt(Long userId, Long attemptId, SubmitAttemptRequest request) {
        SubmitPlan plan = transactionTemplate.execute(status -> prepareSubmit(userId, attemptId, request));
        if (plan == null) {
            throw new IllegalStateException("Submit preparation returned no result.");
        }
        AiAttemptResponse aiResponse = aiServiceClient.gradeAttempt(plan.aiRequest());
        AttemptResultResponse result = transactionTemplate.execute(status ->
                completeSubmit(userId, attemptId, plan, aiResponse));
        if (result == null) {
            throw new IllegalStateException("Submit completion returned no result.");
        }
        return result;
    }

    @Transactional(readOnly = true)
    public AttemptResultResponse getAttempt(Long userId, Long attemptId) {
        Attempt attempt = attemptRepository.findByIdAndOwnerId(attemptId, userId)
                .orElseThrow(AttemptService::attemptNotFound);
        if (attempt.getStatus() != AttemptStatus.SUBMITTED) {
            throw new ApiException(HttpStatus.CONFLICT, "attempt_in_progress", "This attempt has not been submitted yet.");
        }
        Map<String, Object> features = readJson(attempt.getFeaturesJson(), new TypeReference<>() {
        });
        Map<String, Double> probabilities = readJson(attempt.getProbabilitiesJson(), new TypeReference<>() {
        });
        List<Question> questions = sortedQuestions(attempt.getQuiz());
        double elapsedSeconds = durationSeconds(attempt.getStartedAt(), attempt.getSubmittedAt());
        return toResultResponse(attempt, features, probabilities, questions, elapsedSeconds);
    }

    @Transactional(readOnly = true)
    public List<AttemptSummary> listAttempts(Long userId, Long quizId) {
        if (quizId != null && !quizRepository.existsByIdAndOwnerId(quizId, userId)) {
            throw quizNotFound();
        }
        List<Attempt> attempts = quizId == null
                ? attemptRepository.findByOwnerIdAndStatusOrderBySubmittedAtDescIdDesc(userId, AttemptStatus.SUBMITTED)
                : attemptRepository.findByOwnerIdAndQuizIdAndStatusOrderBySubmittedAtDescIdDesc(userId, quizId, AttemptStatus.SUBMITTED);
        return attempts.stream()
                .map(attempt -> new AttemptSummary(
                        attempt.getId(),
                        attempt.getQuiz().getId(),
                        attempt.getQuiz().getTitle(),
                        attempt.getPredictedClass(),
                        attempt.getScorePct(),
                        attempt.getWeightedScore(),
                        attempt.getCorrectCount(),
                        attempt.getWrongCount(),
                        attempt.getSubmittedAt()))
                .toList();
    }

    private SubmitPlan prepareSubmit(Long userId, Long attemptId, SubmitAttemptRequest request) {
        Attempt attempt = attemptRepository.findByIdAndOwnerId(attemptId, userId)
                .orElseThrow(AttemptService::attemptNotFound);
        if (attempt.getStatus() != AttemptStatus.IN_PROGRESS) {
            throw attemptAlreadySubmitted();
        }
        List<Question> questions = sortedQuestions(attempt.getQuiz());
        if (questions.isEmpty()) {
            throw new ApiException(HttpStatus.CONFLICT, "quiz_empty", "This quiz has no questions.");
        }
        Map<String, Question> byCode = new LinkedHashMap<>();
        for (Question question : questions) {
            byCode.put(question.getQuestionCode(), question);
        }
        List<AnswerSubmission> submissions = request == null || request.answers() == null ? List.of() : request.answers();
        Map<String, Integer> selections = new HashMap<>();
        List<FieldViolation> violations = new ArrayList<>();
        for (AnswerSubmission submission : submissions) {
            if (submission == null || submission.questionId() == null || submission.questionId().isBlank()) {
                violations.add(new FieldViolation("answers", "Each answer must include questionId.", "invalid"));
                continue;
            }
            String questionId = submission.questionId().trim();
            if (!byCode.containsKey(questionId)) {
                violations.add(new FieldViolation("answers", "Unknown question_id: " + questionId, "unknown_question"));
                continue;
            }
            if (selections.containsKey(questionId)) {
                violations.add(new FieldViolation("answers", "Duplicate answer for question_id: " + questionId, "duplicate_question"));
                continue;
            }
            selections.put(questionId, submission.selectedIndex());
        }
        if (!violations.isEmpty()) {
            throw new ApiException(HttpStatus.UNPROCESSABLE_ENTITY, "validation_error", "Invalid request data.", violations);
        }
        Instant receivedAt = Instant.now(clock);
        double elapsedSeconds = durationSeconds(attempt.getStartedAt(), receivedAt);
        double timePerQuestion = Math.min(MAX_TIME_PER_QUESTION_SEC, elapsedSeconds / questions.size());
        List<AiAnswerItem> items = new ArrayList<>();
        for (Question question : questions) {
            items.add(new AiAnswerItem(
                    question.getQuestionCode(),
                    question.getDifficulty(),
                    question.getAnswerKey().getCorrectIndex(),
                    selections.get(question.getQuestionCode()),
                    timePerQuestion));
        }
        return new SubmitPlan(new AiAttemptRequest(items), selections, receivedAt, timePerQuestion, elapsedSeconds);
    }

    private AttemptResultResponse completeSubmit(Long userId, Long attemptId, SubmitPlan plan, AiAttemptResponse aiResponse) {
        Attempt attempt = attemptRepository.findByIdAndOwnerId(attemptId, userId)
                .orElseThrow(AttemptService::attemptNotFound);
        if (attempt.getStatus() != AttemptStatus.IN_PROGRESS) {
            throw attemptAlreadySubmitted();
        }
        List<Question> questions = sortedQuestions(attempt.getQuiz());
        validateAiAttempt(aiResponse, questions.size());
        attempt.setStatus(AttemptStatus.SUBMITTED);
        attempt.setSubmittedAt(plan.receivedAt());
        attempt.setTotalQuestions(questions.size());
        attempt.setCorrectCount(aiResponse.correctCount());
        attempt.setWrongCount(aiResponse.wrongCount());
        attempt.setScorePct(aiResponse.scorePct());
        attempt.setWeightedScore(aiResponse.weightedScore());
        attempt.setAvgTimeSec(aiResponse.avgTimeSec());
        attempt.setPredictedClass(aiResponse.predictedClass());
        attempt.setFeaturesJson(writeJson(aiResponse.features()));
        attempt.setProbabilitiesJson(writeJson(aiResponse.probabilities()));
        attempt.getResults().clear();
        for (Question question : questions) {
            Integer selectedIndex = plan.selections().get(question.getQuestionCode());
            AttemptResult result = new AttemptResult();
            result.setAttempt(attempt);
            result.setQuestion(question);
            result.setPosition(question.getPosition());
            result.setSelectedIndex(selectedIndex);
            result.setCorrect(selectedIndex != null && selectedIndex == question.getAnswerKey().getCorrectIndex());
            result.setTimeSec(plan.timePerQuestion());
            attempt.getResults().add(result);
        }
        attemptRepository.save(attempt);
        return toResultResponse(attempt, aiResponse.features(), aiResponse.probabilities(), questions, plan.elapsedSeconds());
    }

    private void validateAiAttempt(AiAttemptResponse response, int expectedQuestions) {
        if (response == null
                || response.totalQuestions() == null
                || response.totalQuestions() != expectedQuestions
                || response.correctCount() == null
                || response.wrongCount() == null
                || response.scorePct() == null
                || response.weightedScore() == null
                || response.avgTimeSec() == null
                || response.features() == null
                || response.predictedClass() == null
                || response.predictedClass().isBlank()
                || response.probabilities() == null
                || response.probabilities().isEmpty()) {
            throw new ApiException(HttpStatus.BAD_GATEWAY, "ai_service_error", "The AI service returned an invalid prediction.");
        }
    }

    private AttemptResultResponse toResultResponse(
            Attempt attempt,
            Map<String, Object> features,
            Map<String, Double> probabilities,
            List<Question> questions,
            double elapsedSeconds) {
        Map<String, AttemptResult> resultByCode = new HashMap<>();
        for (AttemptResult result : attempt.getResults()) {
            resultByCode.put(result.getQuestion().getQuestionCode(), result);
        }
        List<QuestionResult> results = questions.stream()
                .map(question -> {
                    AttemptResult stored = resultByCode.get(question.getQuestionCode());
                    AnswerKey key = question.getAnswerKey();
                    Integer selectedIndex = stored == null ? null : stored.getSelectedIndex();
                    boolean correct = stored != null && stored.isCorrect();
                    return new QuestionResult(
                            question.getQuestionCode(),
                            question.getDifficulty(),
                            question.getQuestionText(),
                            List.copyOf(question.getOptions()),
                            correct,
                            key.getCorrectIndex(),
                            selectedIndex,
                            key.getAnswer(),
                            key.getSourceText());
                })
                .toList();
        return new AttemptResultResponse(
                attempt.getId(),
                attempt.getQuiz().getId(),
                attempt.getQuiz().getTitle(),
                attempt.getTotalQuestions(),
                attempt.getCorrectCount(),
                attempt.getWrongCount(),
                attempt.getScorePct(),
                attempt.getWeightedScore(),
                attempt.getAvgTimeSec(),
                features,
                attempt.getPredictedClass(),
                probabilities,
                round2(elapsedSeconds),
                attempt.getStartedAt(),
                attempt.getSubmittedAt(),
                results);
    }

    private List<Question> sortedQuestions(Quiz quiz) {
        List<Question> questions = new ArrayList<>(quiz.getQuestions());
        questions.sort(Comparator.comparingInt(Question::getPosition));
        return questions;
    }

    private double durationSeconds(Instant start, Instant end) {
        if (start == null || end == null) {
            return 0.0;
        }
        long millis = Math.max(0L, Duration.between(start, end).toMillis());
        return millis / 1000.0;
    }

    private double round2(double value) {
        return Math.round(value * 100.0) / 100.0;
    }

    private String writeJson(Object value) {
        try {
            return objectMapper.writeValueAsString(value);
        } catch (JsonProcessingException ex) {
            throw new IllegalStateException("Could not serialize attempt data.", ex);
        }
    }

    private <T> T readJson(String json, TypeReference<T> type) {
        if (json == null || json.isBlank()) {
            return null;
        }
        try {
            return objectMapper.readValue(json, type);
        } catch (JsonProcessingException ex) {
            throw new IllegalStateException("Stored attempt data is corrupt.", ex);
        }
    }

    private static PublicQuestion toPublicQuestion(Question question) {
        return new PublicQuestion(
                question.getQuestionCode(),
                question.getDifficulty(),
                question.getQuestionText(),
                List.copyOf(question.getOptions()));
    }

    private static ApiException quizNotFound() {
        return new ApiException(HttpStatus.NOT_FOUND, "quiz_not_found", "Quiz not found.");
    }

    private static ApiException attemptNotFound() {
        return new ApiException(HttpStatus.NOT_FOUND, "attempt_not_found", "Attempt not found.");
    }

    private static ApiException attemptAlreadySubmitted() {
        return new ApiException(HttpStatus.CONFLICT, "attempt_already_submitted", "This attempt has already been submitted.");
    }

    private record SubmitPlan(
            AiAttemptRequest aiRequest,
            Map<String, Integer> selections,
            Instant receivedAt,
            double timePerQuestion,
            double elapsedSeconds) {
    }
}
