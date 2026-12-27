package com.mllab.backend.dto.error;

import com.fasterxml.jackson.annotation.JsonInclude;
import java.time.Instant;
import java.util.List;

public record ErrorResponse(ApiError error) {

    @JsonInclude(JsonInclude.Include.NON_NULL)
    public record ApiError(String code, String message, String path, String timestamp, List<FieldViolation> details) {
    }

    public record FieldViolation(String field, String message, String type) {
    }

    public static ErrorResponse of(String code, String message, String path, List<FieldViolation> details) {
        return new ErrorResponse(new ApiError(
                code,
                message,
                path,
                Instant.now().toString(),
                details == null || details.isEmpty() ? null : List.copyOf(details)));
    }
}
