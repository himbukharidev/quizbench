package com.mllab.backend.client;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.mllab.backend.dto.ai.AiDtos.AiAttemptRequest;
import com.mllab.backend.dto.ai.AiDtos.AiAttemptResponse;
import com.mllab.backend.dto.ai.AiDtos.AiCareerRequest;
import com.mllab.backend.dto.ai.AiDtos.AiQuizResponse;
import com.mllab.backend.dto.error.ErrorResponse.FieldViolation;
import java.io.InputStream;
import java.util.ArrayList;
import java.util.List;
import java.util.Map;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.core.ParameterizedTypeReference;
import org.springframework.core.io.ByteArrayResource;
import org.springframework.http.HttpEntity;
import org.springframework.http.HttpStatusCode;
import org.springframework.http.MediaType;
import org.springframework.http.client.ClientHttpResponse;
import org.springframework.http.client.MultipartBodyBuilder;
import org.springframework.stereotype.Component;
import org.springframework.util.MultiValueMap;
import org.springframework.web.client.ResourceAccessException;
import org.springframework.web.client.RestClient;
import org.springframework.web.client.RestClientException;

@Component
public class AiServiceClient {

    private static final Logger log = LoggerFactory.getLogger(AiServiceClient.class);
    private static final ParameterizedTypeReference<Map<String, Object>> MAP_TYPE = new ParameterizedTypeReference<>() {
    };

    private final RestClient client;
    private final ObjectMapper objectMapper;

    public AiServiceClient(RestClient aiRestClient, ObjectMapper objectMapper) {
        this.client = aiRestClient;
        this.objectMapper = objectMapper;
    }

    public AiQuizResponse generateQuiz(String filename, byte[] content, String contentType, Integer seed) {
        ByteArrayResource resource = new ByteArrayResource(content) {
            @Override
            public String getFilename() {
                return filename;
            }
        };
        MultipartBodyBuilder builder = new MultipartBodyBuilder();
        builder.part("file", resource).contentType(resolveMediaType(contentType));
        MultiValueMap<String, HttpEntity<?>> body = builder.build();
        try {
            AiQuizResponse response = client.post()
                    .uri(uriBuilder -> {
                        uriBuilder.path("/documents/quiz");
                        if (seed != null) {
                            uriBuilder.queryParam("seed", seed);
                        }
                        return uriBuilder.build();
                    })
                    .contentType(MediaType.MULTIPART_FORM_DATA)
                    .body(body)
                    .retrieve()
                    .onStatus(HttpStatusCode::isError, this::handleError)
                    .body(AiQuizResponse.class);
            if (response == null) {
                throw new AiServiceException(502, "ai_service_error", "The AI service returned an empty response.");
            }
            return response;
        } catch (ResourceAccessException ex) {
            log.warn("AI service is not reachable: {}", ex.getMessage());
            throw AiServiceException.unreachable();
        } catch (AiServiceException ex) {
            throw ex;
        } catch (RestClientException ex) {
            log.warn("AI service quiz request failed", ex);
            throw new AiServiceException(502, "ai_service_error", "The AI service returned an unreadable response.");
        }
    }

    public AiAttemptResponse gradeAttempt(AiAttemptRequest request) {
        try {
            AiAttemptResponse response = client.post()
                    .uri("/attempts")
                    .contentType(MediaType.APPLICATION_JSON)
                    .body(request)
                    .retrieve()
                    .onStatus(HttpStatusCode::isError, this::handleError)
                    .body(AiAttemptResponse.class);
            if (response == null) {
                throw new AiServiceException(502, "ai_service_error", "The AI service returned an empty response.");
            }
            return response;
        } catch (ResourceAccessException ex) {
            log.warn("AI service is not reachable: {}", ex.getMessage());
            throw AiServiceException.unreachable();
        } catch (AiServiceException ex) {
            throw ex;
        } catch (RestClientException ex) {
            log.warn("AI service grading request failed", ex);
            throw new AiServiceException(502, "ai_service_error", "The AI service returned an unreadable response.");
        }
    }

    public Map<String, Object> health() {
        return getMap("/health");
    }

    public Map<String, Object> modelInfo() {
        return getMap("/model/info");
    }

    public Map<String, Object> careerOptions() {
        return getMap("/career/options");
    }

    public Map<String, Object> recommendCareer(AiCareerRequest request) {
        return postMap("/career/recommend", request);
    }

    private Map<String, Object> getMap(String path) {
        try {
            Map<String, Object> response = client.get()
                    .uri(path)
                    .retrieve()
                    .onStatus(HttpStatusCode::isError, this::handleError)
                    .body(MAP_TYPE);
            if (response == null) {
                throw new AiServiceException(502, "ai_service_error", "The AI service returned an empty response.");
            }
            return response;
        } catch (ResourceAccessException ex) {
            log.warn("AI service is not reachable: {}", ex.getMessage());
            throw AiServiceException.unreachable();
        } catch (AiServiceException ex) {
            throw ex;
        } catch (RestClientException ex) {
            log.warn("AI service request failed for {}", path, ex);
            throw new AiServiceException(502, "ai_service_error", "The AI service returned an unreadable response.");
        }
    }

    private Map<String, Object> postMap(String path, Object body) {
        try {
            Map<String, Object> response = client.post()
                    .uri(path)
                    .contentType(MediaType.APPLICATION_JSON)
                    .body(body)
                    .retrieve()
                    .onStatus(HttpStatusCode::isError, this::handleError)
                    .body(MAP_TYPE);
            if (response == null) {
                throw new AiServiceException(502, "ai_service_error", "The AI service returned an empty response.");
            }
            return response;
        } catch (ResourceAccessException ex) {
            log.warn("AI service is not reachable: {}", ex.getMessage());
            throw AiServiceException.unreachable();
        } catch (AiServiceException ex) {
            throw ex;
        } catch (RestClientException ex) {
            log.warn("AI service request failed for {}", path, ex);
            throw new AiServiceException(502, "ai_service_error", "The AI service returned an unreadable response.");
        }
    }

    private void handleError(org.springframework.http.HttpRequest request, ClientHttpResponse response) throws java.io.IOException {
        int status = response.getStatusCode().value();
        String code = "ai_service_error";
        String message = "The AI service returned an error.";
        List<FieldViolation> details = new ArrayList<>();
        try (InputStream body = response.getBody()) {
            JsonNode root = objectMapper.readTree(body);
            JsonNode error = root.path("error");
            if (error.isObject()) {
                if (error.hasNonNull("code")) {
                    code = error.get("code").asText();
                }
                if (error.hasNonNull("message")) {
                    message = error.get("message").asText();
                }
                JsonNode detailNodes = error.path("details");
                if (detailNodes.isArray()) {
                    for (JsonNode detail : detailNodes) {
                        if (detail.isObject()
                                && detail.hasNonNull("field")
                                && detail.hasNonNull("message")) {
                            String type = detail.hasNonNull("type") ? detail.get("type").asText() : "invalid";
                            details.add(new FieldViolation(
                                    detail.get("field").asText(),
                                    detail.get("message").asText(),
                                    type));
                        }
                    }
                }
            }
        } catch (Exception ex) {
            log.debug("Could not parse AI service error body (status {})", status, ex);
        }
        log.warn("AI service error: status={} code={} message={}", status, code, message);
        throw new AiServiceException(status, code, message, details);
    }

    private MediaType resolveMediaType(String contentType) {
        if (contentType == null || contentType.isBlank()) {
            return MediaType.APPLICATION_OCTET_STREAM;
        }
        try {
            return MediaType.parseMediaType(contentType);
        } catch (IllegalArgumentException ex) {
            return MediaType.APPLICATION_OCTET_STREAM;
        }
    }
}
