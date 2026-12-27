package com.mllab.backend.client;

import com.mllab.backend.dto.error.ErrorResponse.FieldViolation;
import java.util.List;

public class AiServiceException extends RuntimeException {

    private final int status;
    private final String code;
    private final boolean unreachable;
    private final List<FieldViolation> details;

    public AiServiceException(int status, String code, String message) {
        this(status, code, message, null);
    }

    public AiServiceException(int status, String code, String message, List<FieldViolation> details) {
        this(status, code, message, false, details);
    }

    private AiServiceException(
            int status,
            String code,
            String message,
            boolean unreachable,
            List<FieldViolation> details) {
        super(message);
        this.status = status;
        this.code = code;
        this.unreachable = unreachable;
        this.details = details == null || details.isEmpty() ? null : List.copyOf(details);
    }

    public static AiServiceException unreachable() {
        return new AiServiceException(0, "ai_service_unavailable", "The AI service is not reachable.", true, null);
    }

    public int getStatus() {
        return status;
    }

    public String getCode() {
        return code;
    }

    public boolean isUnreachable() {
        return unreachable;
    }

    public List<FieldViolation> getDetails() {
        return details;
    }
}
