package com.mllab.backend.exception;

import com.mllab.backend.client.AiServiceException;
import com.mllab.backend.dto.error.ErrorResponse;
import com.mllab.backend.dto.error.ErrorResponse.FieldViolation;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.validation.ConstraintViolationException;
import java.util.List;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.dao.DataIntegrityViolationException;
import org.springframework.dao.OptimisticLockingFailureException;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.http.converter.HttpMessageNotReadableException;
import org.springframework.security.access.AccessDeniedException;
import org.springframework.validation.FieldError;
import org.springframework.web.HttpMediaTypeNotSupportedException;
import org.springframework.web.HttpRequestMethodNotSupportedException;
import org.springframework.web.bind.MethodArgumentNotValidException;
import org.springframework.web.bind.MissingServletRequestParameterException;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.RestControllerAdvice;
import org.springframework.web.method.annotation.MethodArgumentTypeMismatchException;
import org.springframework.web.multipart.MaxUploadSizeExceededException;
import org.springframework.web.multipart.MultipartException;
import org.springframework.web.multipart.support.MissingServletRequestPartException;
import org.springframework.web.servlet.resource.NoResourceFoundException;

@RestControllerAdvice
public class GlobalExceptionHandler {

    private static final Logger log = LoggerFactory.getLogger(GlobalExceptionHandler.class);

    @ExceptionHandler(ApiException.class)
    public ResponseEntity<ErrorResponse> handleApiException(ApiException ex, HttpServletRequest request) {
        log.warn("Request rejected on {} {}: {} ({})", request.getMethod(), request.getRequestURI(), ex.getCode(), ex.getMessage());
        return build(request, ex.getStatus(), ex.getCode(), ex.getMessage(), ex.getDetails());
    }

    @ExceptionHandler(AiServiceException.class)
    public ResponseEntity<ErrorResponse> handleAiServiceException(AiServiceException ex, HttpServletRequest request) {
        if (ex.isUnreachable()) {
            log.warn("AI service unavailable on {} {}", request.getMethod(), request.getRequestURI());
            return build(request, HttpStatus.SERVICE_UNAVAILABLE, "ai_service_unavailable", "The AI service is not reachable.", null);
        }
        if (ex.getStatus() == 401 || ex.getStatus() == 403) {
            log.error("AI service rejected the backend credentials on {} {}", request.getMethod(), request.getRequestURI());
            return build(request, HttpStatus.BAD_GATEWAY, "ai_service_auth_error", "The AI service rejected the backend credentials.", null);
        }
        HttpStatus status = HttpStatus.resolve(ex.getStatus());
        if (status == null || !status.isError()) {
            status = HttpStatus.BAD_GATEWAY;
        }
        log.warn("AI service error on {} {}: status={} code={}", request.getMethod(), request.getRequestURI(), ex.getStatus(), ex.getCode());
        return build(request, status, ex.getCode(), ex.getMessage(), ex.getDetails());
    }

    @ExceptionHandler(MethodArgumentNotValidException.class)
    public ResponseEntity<ErrorResponse> handleBodyValidation(MethodArgumentNotValidException ex, HttpServletRequest request) {
        List<FieldViolation> details = ex.getBindingResult().getFieldErrors().stream()
                .map(this::toViolation)
                .toList();
        return build(request, HttpStatus.UNPROCESSABLE_ENTITY, "validation_error", "Invalid request data.", details);
    }

    @ExceptionHandler(ConstraintViolationException.class)
    public ResponseEntity<ErrorResponse> handleConstraintViolation(ConstraintViolationException ex, HttpServletRequest request) {
        List<FieldViolation> details = ex.getConstraintViolations().stream()
                .map(violation -> new FieldViolation(
                        violation.getPropertyPath().toString(),
                        violation.getMessage(),
                        violation.getConstraintDescriptor().getAnnotation().annotationType().getSimpleName()))
                .toList();
        return build(request, HttpStatus.UNPROCESSABLE_ENTITY, "validation_error", "Invalid request data.", details);
    }

    @ExceptionHandler(HttpMessageNotReadableException.class)
    public ResponseEntity<ErrorResponse> handleUnreadableBody(HttpMessageNotReadableException ex, HttpServletRequest request) {
        return build(request, HttpStatus.UNPROCESSABLE_ENTITY, "validation_error", "Invalid request data.", null);
    }

    @ExceptionHandler(MethodArgumentTypeMismatchException.class)
    public ResponseEntity<ErrorResponse> handleTypeMismatch(MethodArgumentTypeMismatchException ex, HttpServletRequest request) {
        List<FieldViolation> details = List.of(new FieldViolation(
                ex.getName(),
                "Invalid value.",
                "type_mismatch"));
        return build(request, HttpStatus.UNPROCESSABLE_ENTITY, "validation_error", "Invalid request data.", details);
    }

    @ExceptionHandler(MissingServletRequestPartException.class)
    public ResponseEntity<ErrorResponse> handleMissingPart(MissingServletRequestPartException ex, HttpServletRequest request) {
        List<FieldViolation> details = List.of(new FieldViolation(ex.getRequestPartName(), "Required part is missing.", "missing"));
        return build(request, HttpStatus.UNPROCESSABLE_ENTITY, "validation_error", "Invalid request data.", details);
    }

    @ExceptionHandler(MissingServletRequestParameterException.class)
    public ResponseEntity<ErrorResponse> handleMissingParameter(MissingServletRequestParameterException ex, HttpServletRequest request) {
        List<FieldViolation> details = List.of(new FieldViolation(ex.getParameterName(), "Required parameter is missing.", "missing"));
        return build(request, HttpStatus.UNPROCESSABLE_ENTITY, "validation_error", "Invalid request data.", details);
    }

    @ExceptionHandler(MaxUploadSizeExceededException.class)
    public ResponseEntity<ErrorResponse> handleMaxUploadSize(MaxUploadSizeExceededException ex, HttpServletRequest request) {
        return build(request, HttpStatus.PAYLOAD_TOO_LARGE, "file_too_large", "The uploaded file is too large (maximum 10 MB).", null);
    }

    @ExceptionHandler(MultipartException.class)
    public ResponseEntity<ErrorResponse> handleMultipart(MultipartException ex, HttpServletRequest request) {
        return build(request, HttpStatus.BAD_REQUEST, "invalid_request", "Invalid multipart request.", null);
    }

    @ExceptionHandler(HttpMediaTypeNotSupportedException.class)
    public ResponseEntity<ErrorResponse> handleMediaType(HttpMediaTypeNotSupportedException ex, HttpServletRequest request) {
        return build(request, HttpStatus.UNSUPPORTED_MEDIA_TYPE, "unsupported_media_type", "Unsupported media type.", null);
    }

    @ExceptionHandler(HttpRequestMethodNotSupportedException.class)
    public ResponseEntity<ErrorResponse> handleMethodNotSupported(HttpRequestMethodNotSupportedException ex, HttpServletRequest request) {
        return build(request, HttpStatus.METHOD_NOT_ALLOWED, "http_error", "Method Not Allowed", null);
    }

    @ExceptionHandler(NoResourceFoundException.class)
    public ResponseEntity<ErrorResponse> handleNoResource(NoResourceFoundException ex, HttpServletRequest request) {
        return build(request, HttpStatus.NOT_FOUND, "http_error", "Not Found", null);
    }

    @ExceptionHandler(AccessDeniedException.class)
    public ResponseEntity<ErrorResponse> handleAccessDenied(AccessDeniedException ex, HttpServletRequest request) {
        return build(request, HttpStatus.FORBIDDEN, "forbidden", "Access is denied.", null);
    }

    @ExceptionHandler(DataIntegrityViolationException.class)
    public ResponseEntity<ErrorResponse> handleDataIntegrity(DataIntegrityViolationException ex, HttpServletRequest request) {
        log.warn("Data integrity violation on {} {}: {}", request.getMethod(), request.getRequestURI(), ex.getMostSpecificCause().getMessage());
        return build(request, HttpStatus.CONFLICT, "conflict", "The request conflicts with existing data.", null);
    }

    @ExceptionHandler(OptimisticLockingFailureException.class)
    public ResponseEntity<ErrorResponse> handleOptimisticLock(OptimisticLockingFailureException ex, HttpServletRequest request) {
        return build(request, HttpStatus.CONFLICT, "conflict", "The resource was modified by another request. Please try again.", null);
    }

    @ExceptionHandler(Exception.class)
    public ResponseEntity<ErrorResponse> handleUnexpected(Exception ex, HttpServletRequest request) {
        log.error("Unhandled exception on {} {}", request.getMethod(), request.getRequestURI(), ex);
        return build(request, HttpStatus.INTERNAL_SERVER_ERROR, "internal_server_error", "An unexpected error occurred.", null);
    }

    private FieldViolation toViolation(FieldError error) {
        String type = error.getCode() == null ? "invalid" : error.getCode();
        String message = error.getDefaultMessage() == null ? "Invalid value." : error.getDefaultMessage();
        return new FieldViolation(error.getField(), message, type);
    }

    private ResponseEntity<ErrorResponse> build(
            HttpServletRequest request,
            HttpStatus status,
            String code,
            String message,
            List<FieldViolation> details) {
        return ResponseEntity.status(status)
                .body(ErrorResponse.of(code, message, request.getRequestURI(), details));
    }
}
