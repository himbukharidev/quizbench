package com.mllab.backend.client;

public class AiServiceException extends RuntimeException {

    private final int status;
    private final String code;
    private final boolean unreachable;

    public AiServiceException(int status, String code, String message) {
        this(status, code, message, false);
    }

    private AiServiceException(int status, String code, String message, boolean unreachable) {
        super(message);
        this.status = status;
        this.code = code;
        this.unreachable = unreachable;
    }

    public static AiServiceException unreachable() {
        return new AiServiceException(0, "ai_service_unavailable", "The AI service is not reachable.", true);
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
}
