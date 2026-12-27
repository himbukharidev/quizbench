package com.mllab.backend.exception;

import com.mllab.backend.dto.error.ErrorResponse.FieldViolation;
import java.util.List;
import org.springframework.http.HttpStatus;

public class ApiException extends RuntimeException {

    private final HttpStatus status;
    private final String code;
    private final List<FieldViolation> details;

    public ApiException(HttpStatus status, String code, String message) {
        this(status, code, message, null);
    }

    public ApiException(HttpStatus status, String code, String message, List<FieldViolation> details) {
        super(message);
        this.status = status;
        this.code = code;
        this.details = details == null || details.isEmpty() ? null : List.copyOf(details);
    }

    public HttpStatus getStatus() {
        return status;
    }

    public String getCode() {
        return code;
    }

    public List<FieldViolation> getDetails() {
        return details;
    }
}
