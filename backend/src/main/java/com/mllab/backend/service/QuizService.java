package com.mllab.backend.service;

import com.mllab.backend.client.AiServiceClient;
import com.mllab.backend.domain.AnswerKey;
import com.mllab.backend.domain.Document;
import com.mllab.backend.domain.Question;
import com.mllab.backend.domain.Quiz;
import com.mllab.backend.domain.User;
import com.mllab.backend.dto.ai.AiDtos.AiAnswerKey;
import com.mllab.backend.dto.ai.AiDtos.AiQuestion;
import com.mllab.backend.dto.ai.AiDtos.AiQuizResponse;
import com.mllab.backend.dto.error.ErrorResponse.FieldViolation;
import com.mllab.backend.dto.quiz.QuizDtos.DifficultyMix;
import com.mllab.backend.dto.quiz.QuizDtos.PublicQuestion;
import com.mllab.backend.dto.quiz.QuizDtos.QuizPublicResponse;
import com.mllab.backend.dto.quiz.QuizDtos.QuizSummary;
import com.mllab.backend.exception.ApiException;
import com.mllab.backend.repository.DocumentRepository;
import com.mllab.backend.repository.QuizRepository;
import com.mllab.backend.repository.UserRepository;
import java.io.IOException;
import java.time.Clock;
import java.time.Instant;
import java.util.ArrayList;
import java.util.HashSet;
import java.util.List;
import java.util.Set;
import org.springframework.http.HttpStatus;
import org.springframework.http.MediaType;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.transaction.support.TransactionTemplate;
import org.springframework.web.multipart.MultipartFile;

@Service
public class QuizService {

    public static final long MAX_FILE_BYTES = 10L * 1024 * 1024;
    private static final Set<String> DIFFICULTIES = Set.of("easy", "medium", "hard");

    private final AiServiceClient aiServiceClient;
    private final DocumentRepository documentRepository;
    private final QuizRepository quizRepository;
    private final UserRepository userRepository;
    private final TransactionTemplate transactionTemplate;
    private final Clock clock;

    public QuizService(
            AiServiceClient aiServiceClient,
            DocumentRepository documentRepository,
            QuizRepository quizRepository,
            UserRepository userRepository,
            TransactionTemplate transactionTemplate,
            Clock clock) {
        this.aiServiceClient = aiServiceClient;
        this.documentRepository = documentRepository;
        this.quizRepository = quizRepository;
        this.userRepository = userRepository;
        this.transactionTemplate = transactionTemplate;
        this.clock = clock;
    }

    public QuizPublicResponse createQuiz(Long userId, MultipartFile file, Integer seed) {
        if (seed != null && seed < 0) {
            throw new ApiException(
                    HttpStatus.UNPROCESSABLE_ENTITY,
                    "validation_error",
                    "Invalid request data.",
                    List.of(new FieldViolation("seed", "must be greater than or equal to 0", "greater_than_equal")));
        }
        if (file == null || file.isEmpty()) {
            throw new ApiException(HttpStatus.UNPROCESSABLE_ENTITY, "invalid_document", "The uploaded document is empty.");
        }
        if (file.getSize() > MAX_FILE_BYTES) {
            throw new ApiException(HttpStatus.PAYLOAD_TOO_LARGE, "file_too_large", "The uploaded file is too large (maximum 10 MB).");
        }
        String filename = sanitizeFilename(file.getOriginalFilename());
        String contentType = file.getContentType() == null || file.getContentType().isBlank()
                ? MediaType.APPLICATION_OCTET_STREAM_VALUE
                : file.getContentType();
        byte[] content;
        try {
            content = file.getBytes();
        } catch (IOException ex) {
            throw new ApiException(HttpStatus.BAD_REQUEST, "invalid_request", "Could not read the uploaded file.");
        }
        if (content.length == 0) {
            throw new ApiException(HttpStatus.UNPROCESSABLE_ENTITY, "invalid_document", "The uploaded document is empty.");
        }
        AiQuizResponse aiResponse = aiServiceClient.generateQuiz(filename, content, contentType, seed);
        validateAiQuiz(aiResponse);
        QuizPublicResponse saved = transactionTemplate.execute(status ->
                persist(userId, filename, contentType, content.length, seed, aiResponse));
        if (saved == null) {
            throw new IllegalStateException("Quiz persistence returned no result.");
        }
        return saved;
    }

    @Transactional(readOnly = true)
    public List<QuizSummary> listQuizzes(Long userId) {
        return quizRepository.findByOwnerIdOrderByCreatedAtDescIdDesc(userId).stream()
                .map(quiz -> new QuizSummary(
                        quiz.getId(),
                        quiz.getDocument().getId(),
                        quiz.getTitle(),
                        quiz.getQuestionCount(),
                        mixOfQuiz(quiz),
                        quiz.getCreatedAt()))
                .toList();
    }

    @Transactional(readOnly = true)
    public QuizPublicResponse getQuiz(Long userId, Long quizId) {
        Quiz quiz = quizRepository.findByIdAndOwnerId(quizId, userId)
                .orElseThrow(QuizService::quizNotFound);
        return toPublic(quiz);
    }

    private QuizPublicResponse persist(
            Long userId,
            String filename,
            String contentType,
            long sizeBytes,
            Integer seed,
            AiQuizResponse aiResponse) {
        User owner = userRepository.getReferenceById(userId);
        Instant now = Instant.now(clock);
        String title = aiResponse.title() == null || aiResponse.title().isBlank()
                ? "Untitled"
                : aiResponse.title().trim();
        Document document = new Document(owner, filename, title, contentType, sizeBytes, now);
        documentRepository.save(document);
        DifficultyMix mix = mixOfAiQuestions(aiResponse.questions());
        Quiz quiz = new Quiz();
        quiz.setOwner(owner);
        quiz.setDocument(document);
        quiz.setTitle(title);
        quiz.setQuestionCount(aiResponse.questions().size());
        quiz.setHardCount(mix.hard());
        quiz.setMediumCount(mix.medium());
        quiz.setEasyCount(mix.easy());
        quiz.setSeed(seed);
        quiz.setExternalDocumentId(aiResponse.documentId());
        quiz.setCreatedAt(now);
        int position = 0;
        for (AiQuestion aiQuestion : aiResponse.questions()) {
            Question question = new Question();
            question.setPosition(position++);
            question.setQuestionCode(aiQuestion.questionId());
            question.setDifficulty(aiQuestion.difficulty());
            question.setQuestionText(aiQuestion.question());
            question.setOptions(new ArrayList<>(aiQuestion.options()));
            AiAnswerKey key = aiResponse.answerKey().get(aiQuestion.questionId());
            question.setAnswerKey(new AnswerKey(key.correctIndex(), key.answer(), key.sourceText()));
            quiz.addQuestion(question);
        }
        quizRepository.save(quiz);
        return toPublic(quiz);
    }

    private void validateAiQuiz(AiQuizResponse response) {
        if (response == null || response.questions() == null || response.questions().isEmpty() || response.answerKey() == null) {
            throw invalidAiQuiz();
        }
        Set<String> seen = new HashSet<>();
        for (AiQuestion question : response.questions()) {
            if (question == null || question.questionId() == null || question.questionId().isBlank()) {
                throw invalidAiQuiz();
            }
            if (!seen.add(question.questionId())) {
                throw invalidAiQuiz();
            }
            if (!DIFFICULTIES.contains(question.difficulty())) {
                throw invalidAiQuiz();
            }
            if (question.question() == null || question.question().isBlank()) {
                throw invalidAiQuiz();
            }
            if (question.options() == null || question.options().size() != 4 || question.options().stream().anyMatch(option -> option == null || option.isBlank())) {
                throw invalidAiQuiz();
            }
            AiAnswerKey key = response.answerKey().get(question.questionId());
            if (key == null || key.correctIndex() == null || key.correctIndex() < 0 || key.correctIndex() > 3 || key.answer() == null) {
                throw invalidAiQuiz();
            }
        }
    }

    private DifficultyMix mixOfAiQuestions(List<AiQuestion> questions) {
        int hard = 0;
        int medium = 0;
        int easy = 0;
        for (AiQuestion question : questions) {
            switch (question.difficulty()) {
                case "hard" -> hard++;
                case "medium" -> medium++;
                case "easy" -> easy++;
                default -> throw invalidAiQuiz();
            }
        }
        return new DifficultyMix(hard, medium, easy);
    }

    private DifficultyMix mixOfQuiz(Quiz quiz) {
        return new DifficultyMix(quiz.getHardCount(), quiz.getMediumCount(), quiz.getEasyCount());
    }

    private QuizPublicResponse toPublic(Quiz quiz) {
        List<PublicQuestion> questions = quiz.getQuestions().stream()
                .map(QuizService::toPublicQuestion)
                .toList();
        return new QuizPublicResponse(
                quiz.getId(),
                quiz.getDocument().getId(),
                quiz.getTitle(),
                quiz.getQuestionCount(),
                mixOfQuiz(quiz),
                quiz.getCreatedAt(),
                questions);
    }

    private static PublicQuestion toPublicQuestion(Question question) {
        return new PublicQuestion(
                question.getQuestionCode(),
                question.getDifficulty(),
                question.getQuestionText(),
                List.copyOf(question.getOptions()));
    }

    private String sanitizeFilename(String originalFilename) {
        if (originalFilename == null || originalFilename.isBlank()) {
            return "document";
        }
        String cleaned = originalFilename.replace('\\', '/');
        int slash = cleaned.lastIndexOf('/');
        if (slash >= 0) {
            cleaned = cleaned.substring(slash + 1);
        }
        cleaned = cleaned.trim();
        if (cleaned.isEmpty()) {
            return "document";
        }
        return cleaned.length() > 255 ? cleaned.substring(0, 255) : cleaned;
    }

    private static ApiException invalidAiQuiz() {
        return new ApiException(HttpStatus.BAD_GATEWAY, "ai_service_error", "The AI service returned an invalid quiz.");
    }

    private static ApiException quizNotFound() {
        return new ApiException(HttpStatus.NOT_FOUND, "quiz_not_found", "Quiz not found.");
    }
}
