package com.mllab.backend.service;

import com.mllab.backend.client.AiServiceClient;
import com.mllab.backend.client.AiServiceException;
import com.mllab.backend.dto.ai.AiDtos.AiCareerRequest;
import com.mllab.backend.dto.career.CareerDtos.CareerProfileRequest;
import com.mllab.backend.dto.error.ErrorResponse.FieldViolation;
import com.mllab.backend.exception.ApiException;
import java.util.ArrayList;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Map;
import org.springframework.http.HttpStatus;
import org.springframework.stereotype.Service;

@Service
public class CareerService {

    private static final List<String> REQUIRED_NAMED_KEYS = List.of("interests", "subjects", "tech_areas");
    private static final List<String> REQUIRED_CATEGORY_KEYS = List.of("skills", "abilities");
    private static final List<String> RECOMMENDATION_LIST_KEYS = List.of(
            "matching_skills",
            "skills_to_improve",
            "relevant_abilities",
            "matching_abilities",
            "matching_interests",
            "matching_subjects",
            "related_software");

    private final AiServiceClient aiServiceClient;

    public CareerService(AiServiceClient aiServiceClient) {
        this.aiServiceClient = aiServiceClient;
    }

    public Map<String, Object> options() {
        Map<String, Object> options = aiServiceClient.careerOptions();
        validateOptions(options);
        return options;
    }

    public Map<String, Object> recommend(CareerProfileRequest request) {
        List<FieldViolation> violations = new ArrayList<>();
        List<String> interests = normalize(
                request == null ? null : request.interests(), "interests", "interest", true, violations);
        List<String> skills = normalize(
                request == null ? null : request.skills(), "skills", "skill", true, violations);
        List<String> abilities = normalize(
                request == null ? null : request.abilities(), "abilities", "ability", true, violations);
        List<String> subjects = normalize(
                request == null ? null : request.subjects(), "subjects", "subject", true, violations);
        List<String> techAreas = normalize(
                request == null ? null : request.techAreas(), "techAreas", "technology area", true, violations);
        List<String> softwareTools = normalize(
                request == null ? null : request.softwareTools(), "softwareTools", "software tool", false, violations);
        if (!violations.isEmpty()) {
            throw new ApiException(
                    HttpStatus.UNPROCESSABLE_ENTITY, "validation_error", "Invalid career profile.", violations);
        }

        AiCareerRequest aiRequest = new AiCareerRequest(
                interests, skills, abilities, subjects, techAreas, softwareTools);
        try {
            Map<String, Object> response = aiServiceClient.recommendCareer(aiRequest);
            validateRecommendationResponse(response);
            return response;
        } catch (AiServiceException ex) {
            throw remapValidationFields(ex);
        }
    }

    private List<String> normalize(
            List<String> values,
            String field,
            String label,
            boolean required,
            List<FieldViolation> violations) {
        LinkedHashSet<String> cleaned = new LinkedHashSet<>();
        if (values != null) {
            for (String value : values) {
                if (value == null || value.isBlank()) {
                    continue;
                }
                cleaned.add(value.trim());
            }
        }
        if (required && cleaned.isEmpty()) {
            violations.add(new FieldViolation(field, "Select at least one " + label + ".", "missing"));
        }
        return List.copyOf(cleaned);
    }

    private void validateOptions(Map<String, Object> options) {
        boolean valid = options != null
                && isPositiveNumber(options.get("occupation_count"))
                && isNonBlankString(options.get("score_note"))
                && REQUIRED_NAMED_KEYS.stream().allMatch(key -> hasDescribedEntries(options.get(key)))
                && REQUIRED_CATEGORY_KEYS.stream().allMatch(key -> hasCategorizedEntries(options.get(key)))
                && isStringList(options.get("software_tools"));
        if (!valid) {
            throw invalidAiResponse("The AI service returned invalid career options.");
        }
    }

    private void validateRecommendationResponse(Map<String, Object> response) {
        if (response == null
                || !isPositiveNumber(response.get("occupation_count"))
                || !isNonBlankString(response.get("score_note"))
                || !(response.get("recommendations") instanceof List<?> recommendations)
                || recommendations.isEmpty()) {
            throw invalidAiResponse("The AI service returned an invalid career recommendation.");
        }
        for (Object item : recommendations) {
            if (!isRecommendation(item)) {
                throw invalidAiResponse("The AI service returned an invalid career recommendation.");
            }
        }
    }

    private boolean isRecommendation(Object item) {
        if (!(item instanceof Map<?, ?> rec)) {
            return false;
        }
        return isNonBlankString(rec.get("occupation_code"))
                && isNonBlankString(rec.get("title"))
                && isScore(rec.get("score"))
                && isNonBlankString(rec.get("description"))
                && isNonBlankString(rec.get("explanation"))
                && RECOMMENDATION_LIST_KEYS.stream().allMatch(key -> isStringList(rec.get(key)));
    }

    private boolean hasDescribedEntries(Object value) {
        if (!(value instanceof List<?> entries)) {
            return false;
        }
        for (Object item : entries) {
            if (!(item instanceof Map<?, ?> entry)
                    || !isNonBlankString(entry.get("name"))
                    || !isNonBlankString(entry.get("description"))) {
                return false;
            }
        }
        return true;
    }

    private boolean hasCategorizedEntries(Object value) {
        if (!(value instanceof List<?> entries)) {
            return false;
        }
        for (Object item : entries) {
            if (!(item instanceof Map<?, ?> entry)
                    || !isNonBlankString(entry.get("name"))
                    || !isNonBlankString(entry.get("category"))) {
                return false;
            }
        }
        return true;
    }

    private boolean isStringList(Object value) {
        if (!(value instanceof List<?> items)) {
            return false;
        }
        for (Object item : items) {
            if (!(item instanceof String text) || text.isBlank()) {
                return false;
            }
        }
        return true;
    }

    private boolean isNonBlankString(Object value) {
        return value instanceof String text && !text.isBlank();
    }

    private boolean isPositiveNumber(Object value) {
        return value instanceof Number number
                && Double.isFinite(number.doubleValue())
                && number.doubleValue() > 0.0;
    }

    private boolean isScore(Object value) {
        if (!(value instanceof Number number)) {
            return false;
        }
        double score = number.doubleValue();
        return Double.isFinite(score) && score >= 0.0 && score <= 1.0;
    }

    private AiServiceException remapValidationFields(AiServiceException ex) {
        if (ex.getDetails() == null) {
            return ex;
        }
        List<FieldViolation> mapped = ex.getDetails().stream()
                .map(detail -> new FieldViolation(
                        mapField(detail.field()), detail.message(), detail.type()))
                .toList();
        return new AiServiceException(ex.getStatus(), ex.getCode(), ex.getMessage(), mapped);
    }

    private String mapField(String field) {
        return switch (field) {
            case "tech_areas" -> "techAreas";
            case "software_tools" -> "softwareTools";
            default -> field;
        };
    }

    private ApiException invalidAiResponse(String message) {
        return new ApiException(HttpStatus.BAD_GATEWAY, "ai_service_error", message);
    }
}
