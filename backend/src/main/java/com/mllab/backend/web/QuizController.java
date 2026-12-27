package com.mllab.backend.web;

import com.mllab.backend.dto.quiz.QuizDtos.QuizPublicResponse;
import com.mllab.backend.dto.quiz.QuizDtos.QuizSummary;
import com.mllab.backend.dto.quiz.QuizDtos.StartAttemptResponse;
import com.mllab.backend.security.AuthPrincipal;
import com.mllab.backend.service.AttemptService;
import com.mllab.backend.service.QuizService;
import java.util.List;
import org.springframework.http.HttpStatus;
import org.springframework.http.MediaType;
import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RequestPart;
import org.springframework.web.bind.annotation.ResponseStatus;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.multipart.MultipartFile;

@RestController
@RequestMapping("/api")
public class QuizController {

    private final QuizService quizService;
    private final AttemptService attemptService;

    public QuizController(QuizService quizService, AttemptService attemptService) {
        this.quizService = quizService;
        this.attemptService = attemptService;
    }

    @PostMapping(value = "/documents/quiz", consumes = MediaType.MULTIPART_FORM_DATA_VALUE)
    @ResponseStatus(HttpStatus.CREATED)
    public QuizPublicResponse upload(
            @AuthenticationPrincipal AuthPrincipal principal,
            @RequestPart("file") MultipartFile file,
            @RequestParam(name = "seed", required = false) Integer seed) {
        return quizService.createQuiz(principal.id(), file, seed);
    }

    @GetMapping("/quizzes")
    public List<QuizSummary> listQuizzes(@AuthenticationPrincipal AuthPrincipal principal) {
        return quizService.listQuizzes(principal.id());
    }

    @GetMapping("/quizzes/{quizId}")
    public QuizPublicResponse getQuiz(
            @AuthenticationPrincipal AuthPrincipal principal,
            @PathVariable Long quizId) {
        return quizService.getQuiz(principal.id(), quizId);
    }

    @PostMapping("/quizzes/{quizId}/attempts")
    @ResponseStatus(HttpStatus.CREATED)
    public StartAttemptResponse startAttempt(
            @AuthenticationPrincipal AuthPrincipal principal,
            @PathVariable Long quizId) {
        return attemptService.startAttempt(principal.id(), quizId);
    }
}
