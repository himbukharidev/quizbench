package com.mllab.backend;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.mllab.backend.client.AiServiceClient;
import com.mllab.backend.client.AiServiceException;
import com.mllab.backend.dto.ai.AiDtos.AiCareerRequest;
import com.mllab.backend.dto.error.ErrorResponse.FieldViolation;
import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.HashSet;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Set;
import org.junit.jupiter.api.Test;
import org.mockito.ArgumentCaptor;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.context.annotation.Import;
import org.springframework.http.MediaType;
import org.springframework.test.context.bean.override.mockito.MockitoBean;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.web.servlet.MvcResult;

import static org.hamcrest.Matchers.hasSize;
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.when;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@SpringBootTest
@AutoConfigureMockMvc
@Import(TestClockConfig.class)
class CareerApiIntegrationTest {

    private static final String PROFILE = """
            {"interests":["Investigative"," Investigative "],
             "skills":["Programming"],
             "abilities":["Deductive Reasoning"],
             "subjects":["Technology & Computing"],
             "techAreas":["Software Development"],
             "softwareTools":["Python"]}
            """;

    private static final String PROFILE_WITHOUT_TOOLS = """
            {"interests":["Investigative"],
             "skills":["Programming"],
             "abilities":["Deductive Reasoning"],
             "subjects":["Technology & Computing"],
             "techAreas":["Software Development"]}
            """;

    @Autowired
    private MockMvc mockMvc;

    @Autowired
    private ObjectMapper objectMapper;

    @MockitoBean
    private AiServiceClient aiServiceClient;

    @Test
    void careerEndpointsRequireAuthentication() throws Exception {
        mockMvc.perform(get("/api/career/options"))
                .andExpect(status().isUnauthorized())
                .andExpect(jsonPath("$.error.code").value("unauthorized"));

        mockMvc.perform(post("/api/career/recommend")
                        .contentType(MediaType.APPLICATION_JSON)
                        .content(PROFILE))
                .andExpect(status().isUnauthorized())
                .andExpect(jsonPath("$.error.code").value("unauthorized"));

        verifyNoInteractions(aiServiceClient);
    }

    @Test
    void careerOptionsAreProxiedForAuthenticatedUser() throws Exception {
        String token = registerUser("career_options");
        when(aiServiceClient.careerOptions()).thenReturn(sampleOptions());

        mockMvc.perform(get("/api/career/options").header("Authorization", "Bearer " + token))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.occupation_count").value(910))
                .andExpect(jsonPath("$.score_note").isNotEmpty())
                .andExpect(jsonPath("$.interests[0].name").value("Investigative"))
                .andExpect(jsonPath("$.interests[0].description").isNotEmpty())
                .andExpect(jsonPath("$.skills[0].name").value("Programming"))
                .andExpect(jsonPath("$.skills[0].category").value("Essential"))
                .andExpect(jsonPath("$.abilities[0].name").value("Deductive Reasoning"))
                .andExpect(jsonPath("$.abilities[0].category").value("Cognitive"))
                .andExpect(jsonPath("$.subjects[0].name").value("Science"))
                .andExpect(jsonPath("$.tech_areas[0].name").value("Software Development"))
                .andExpect(jsonPath("$.software_tools[0]").value("Python"));

        verify(aiServiceClient).careerOptions();
    }

    @Test
    void invalidCareerOptionsFromAiReturnBadGatewayOrUnavailable() throws Exception {
        String token = registerUser("career_bad_options");
        when(aiServiceClient.careerOptions()).thenReturn(Map.of("occupation_count", 910));

        mockMvc.perform(get("/api/career/options").header("Authorization", "Bearer " + token))
                .andExpect(status().isBadGateway())
                .andExpect(jsonPath("$.error.code").value("ai_service_error"))
                .andExpect(jsonPath("$.error.message").value("The AI service returned invalid career options."));

        when(aiServiceClient.careerOptions()).thenThrow(AiServiceException.unreachable());

        mockMvc.perform(get("/api/career/options").header("Authorization", "Bearer " + token))
                .andExpect(status().isServiceUnavailable())
                .andExpect(jsonPath("$.error.code").value("ai_service_unavailable"));
    }

    @Test
    void careerRecommendationIsCleanedAndForwardedInSnakeCase() throws Exception {
        String token = registerUser("career_ok");
        when(aiServiceClient.recommendCareer(any())).thenReturn(sampleRecommendation());

        mockMvc.perform(post("/api/career/recommend")
                        .header("Authorization", "Bearer " + token)
                        .contentType(MediaType.APPLICATION_JSON)
                        .content(PROFILE))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.occupation_count").value(910))
                .andExpect(jsonPath("$.score_note").isNotEmpty())
                .andExpect(jsonPath("$.recommendations", hasSize(5)))
                .andExpect(jsonPath("$.recommendations[0].occupation_code").value("15-1252.00"))
                .andExpect(jsonPath("$.recommendations[0].title").value("Software Developers"))
                .andExpect(jsonPath("$.recommendations[0].matching_skills[0]").value("Programming"))
                .andExpect(jsonPath("$.recommendations[0].skills_to_improve[0]").value("Systems Analysis"))
                .andExpect(jsonPath("$.recommendations[0].relevant_abilities[0]").value("Deductive Reasoning"))
                .andExpect(jsonPath("$.recommendations[0].matching_abilities[0]").value("Deductive Reasoning"))
                .andExpect(jsonPath("$.recommendations[0].matching_interests[0]").value("Investigative"))
                .andExpect(jsonPath("$.recommendations[0].matching_subjects[0]").value("Technology & Computing"))
                .andExpect(jsonPath("$.recommendations[0].related_software[0]").value("Python"));

        ArgumentCaptor<AiCareerRequest> captor = ArgumentCaptor.forClass(AiCareerRequest.class);
        verify(aiServiceClient).recommendCareer(captor.capture());
        AiCareerRequest forwarded = captor.getValue();
        assertEquals(List.of("Investigative"), forwarded.interests());
        assertEquals(List.of("Programming"), forwarded.skills());
        assertEquals(List.of("Deductive Reasoning"), forwarded.abilities());
        assertEquals(List.of("Technology & Computing"), forwarded.subjects());
        assertEquals(List.of("Software Development"), forwarded.techAreas());
        assertEquals(List.of("Python"), forwarded.softwareTools());

        String forwardedJson = objectMapper.writeValueAsString(forwarded);
        assertTrue(forwardedJson.contains("\"tech_areas\""));
        assertTrue(forwardedJson.contains("\"software_tools\""));
        assertFalse(forwardedJson.contains("\"techAreas\""));
        assertFalse(forwardedJson.contains("\"softwareTools\""));
    }

    @Test
    void omittedSoftwareToolsAreForwardedAsEmptyList() throws Exception {
        String token = registerUser("career_no_tools");
        when(aiServiceClient.recommendCareer(any())).thenReturn(sampleRecommendation());

        mockMvc.perform(post("/api/career/recommend")
                        .header("Authorization", "Bearer " + token)
                        .contentType(MediaType.APPLICATION_JSON)
                        .content(PROFILE_WITHOUT_TOOLS))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.recommendations", hasSize(5)));

        ArgumentCaptor<AiCareerRequest> captor = ArgumentCaptor.forClass(AiCareerRequest.class);
        verify(aiServiceClient).recommendCareer(captor.capture());
        assertEquals(List.of("Software Development"), captor.getValue().techAreas());
        assertEquals(List.of(), captor.getValue().softwareTools());
    }

    @Test
    void missingProfileGroupsAreRejectedBeforeCallingAi() throws Exception {
        String token = registerUser("career_missing");
        String emptyGroups = """
                {"interests":[],"skills":[],"abilities":[],"subjects":[],"techAreas":[]}
                """;

        MvcResult result = mockMvc.perform(post("/api/career/recommend")
                        .header("Authorization", "Bearer " + token)
                        .contentType(MediaType.APPLICATION_JSON)
                        .content(emptyGroups))
                .andExpect(status().isUnprocessableEntity())
                .andExpect(jsonPath("$.error.code").value("validation_error"))
                .andExpect(jsonPath("$.error.message").value("Invalid career profile."))
                .andExpect(jsonPath("$.error.path").value("/api/career/recommend"))
                .andReturn();

        JsonNode error = errorOf(result);
        assertEquals(
                Set.of("interests", "skills", "abilities", "subjects", "techAreas"),
                detailFields(error));
        for (JsonNode detail : error.path("details")) {
            assertEquals("missing", detail.path("type").asText());
            assertTrue(detail.path("message").asText().startsWith("Select at least one "));
        }
        JsonNode techAreaDetail = detailFor(error, "techAreas");
        assertEquals("Select at least one technology area.", techAreaDetail.path("message").asText());
        verifyNoInteractions(aiServiceClient);
    }

    @Test
    void beanValidationRejectsMissingOversizedAndBlankGroups() throws Exception {
        String token = registerUser("career_bean");
        String missingInterests = """
                {"skills":["Programming"],"abilities":["Deductive Reasoning"],
                 "subjects":["Science"],"techAreas":["Software Development"]}
                """;
        MvcResult missing = mockMvc.perform(post("/api/career/recommend")
                        .header("Authorization", "Bearer " + token)
                        .contentType(MediaType.APPLICATION_JSON)
                        .content(missingInterests))
                .andExpect(status().isUnprocessableEntity())
                .andExpect(jsonPath("$.error.code").value("validation_error"))
                .andReturn();
        JsonNode missingDetail = detailFor(errorOf(missing), "interests");
        assertEquals("NotNull", missingDetail.path("type").asText());
        assertEquals("must not be null", missingDetail.path("message").asText());

        List<String> tooManySkills = new ArrayList<>();
        for (int index = 0; index < 36; index++) {
            tooManySkills.add("Programming");
        }
        Map<String, Object> oversized = validPayload();
        oversized.put("skills", tooManySkills);
        MvcResult oversizedResult = mockMvc.perform(post("/api/career/recommend")
                        .header("Authorization", "Bearer " + token)
                        .contentType(MediaType.APPLICATION_JSON)
                        .content(objectMapper.writeValueAsString(oversized)))
                .andExpect(status().isUnprocessableEntity())
                .andExpect(jsonPath("$.error.code").value("validation_error"))
                .andReturn();
        JsonNode oversizedDetail = detailFor(errorOf(oversizedResult), "skills");
        assertEquals("Size", oversizedDetail.path("type").asText());
        assertEquals("must contain at most 35 skills", oversizedDetail.path("message").asText());

        Map<String, Object> blank = validPayload();
        blank.put("abilities", List.of("   "));
        MvcResult blankResult = mockMvc.perform(post("/api/career/recommend")
                        .header("Authorization", "Bearer " + token)
                        .contentType(MediaType.APPLICATION_JSON)
                        .content(objectMapper.writeValueAsString(blank)))
                .andExpect(status().isUnprocessableEntity())
                .andExpect(jsonPath("$.error.code").value("validation_error"))
                .andReturn();
        JsonNode blankDetail = detailFor(errorOf(blankResult), "abilities");
        assertEquals("NotBlank", blankDetail.path("type").asText());
        assertEquals("must not be blank", blankDetail.path("message").asText());

        verifyNoInteractions(aiServiceClient);
    }

    @Test
    void careerAiErrorsAreMappedAndValidationDetailsForwarded() throws Exception {
        String token = registerUser("career_ai_errors");

        when(aiServiceClient.recommendCareer(any()))
                .thenThrow(AiServiceException.unreachable())
                .thenThrow(new AiServiceException(
                        503,
                        "career_model_not_loaded",
                        "The career recommendation model is not loaded. Train it with step9_train_career_model.py first."))
                .thenThrow(new AiServiceException(
                        422,
                        "validation_error",
                        "Invalid career profile.",
                        List.of(
                                new FieldViolation("tech_areas", "Unknown technology area option: 'Astrology'.", "unknown_value"),
                                new FieldViolation("software_tools", "Unknown software tool option: 'Magic'.", "unknown_value"))))
                .thenThrow(new AiServiceException(
                        500, "career_prediction_failed", "The career model could not score this profile."));

        mockMvc.perform(post("/api/career/recommend")
                        .header("Authorization", "Bearer " + token)
                        .contentType(MediaType.APPLICATION_JSON)
                        .content(PROFILE))
                .andExpect(status().isServiceUnavailable())
                .andExpect(jsonPath("$.error.code").value("ai_service_unavailable"))
                .andExpect(jsonPath("$.error.message").value("The AI service is not reachable."));

        mockMvc.perform(post("/api/career/recommend")
                        .header("Authorization", "Bearer " + token)
                        .contentType(MediaType.APPLICATION_JSON)
                        .content(PROFILE))
                .andExpect(status().isServiceUnavailable())
                .andExpect(jsonPath("$.error.code").value("career_model_not_loaded"))
                .andExpect(jsonPath("$.error.message").value(
                        "The career recommendation model is not loaded. Train it with step9_train_career_model.py first."));

        MvcResult validation = mockMvc.perform(post("/api/career/recommend")
                        .header("Authorization", "Bearer " + token)
                        .contentType(MediaType.APPLICATION_JSON)
                        .content(PROFILE))
                .andExpect(status().isUnprocessableEntity())
                .andExpect(jsonPath("$.error.code").value("validation_error"))
                .andExpect(jsonPath("$.error.message").value("Invalid career profile."))
                .andExpect(jsonPath("$.error.details", hasSize(2)))
                .andReturn();
        JsonNode error = errorOf(validation);
        assertEquals(Set.of("techAreas", "softwareTools"), detailFields(error));
        JsonNode techAreaDetail = detailFor(error, "techAreas");
        assertEquals("Unknown technology area option: 'Astrology'.", techAreaDetail.path("message").asText());
        assertEquals("unknown_value", techAreaDetail.path("type").asText());
        JsonNode toolDetail = detailFor(error, "softwareTools");
        assertEquals("Unknown software tool option: 'Magic'.", toolDetail.path("message").asText());
        assertEquals("unknown_value", toolDetail.path("type").asText());

        mockMvc.perform(post("/api/career/recommend")
                        .header("Authorization", "Bearer " + token)
                        .contentType(MediaType.APPLICATION_JSON)
                        .content(PROFILE))
                .andExpect(status().isInternalServerError())
                .andExpect(jsonPath("$.error.code").value("career_prediction_failed"))
                .andExpect(jsonPath("$.error.message").value("The career model could not score this profile."));
    }

    @Test
    void malformedCareerRecommendationFromAiReturnsBadGateway() throws Exception {
        String token = registerUser("career_bad_recommendation");
        Map<String, Object> malformed = new LinkedHashMap<>(sampleRecommendation());
        malformed.put("recommendations", List.of(Map.of(
                "occupation_code", "15-1252.00",
                "title", "Software Developers")));
        when(aiServiceClient.recommendCareer(any())).thenReturn(malformed);

        mockMvc.perform(post("/api/career/recommend")
                        .header("Authorization", "Bearer " + token)
                        .contentType(MediaType.APPLICATION_JSON)
                        .content(PROFILE))
                .andExpect(status().isBadGateway())
                .andExpect(jsonPath("$.error.code").value("ai_service_error"))
                .andExpect(jsonPath("$.error.message").value(
                        "The AI service returned an invalid career recommendation."));
    }

    private String registerUser(String username) throws Exception {
        String body = objectMapper.writeValueAsString(Map.of(
                "username", username,
                "password", "password123",
                "displayName", username + " User"));
        MvcResult result = mockMvc.perform(post("/api/auth/register")
                        .contentType(MediaType.APPLICATION_JSON)
                        .content(body))
                .andExpect(status().isCreated())
                .andReturn();
        return objectMapper.readTree(result.getResponse().getContentAsString(StandardCharsets.UTF_8))
                .get("token").asText();
    }

    private Map<String, Object> validPayload() {
        Map<String, Object> payload = new LinkedHashMap<>();
        payload.put("interests", List.of("Investigative"));
        payload.put("skills", List.of("Programming"));
        payload.put("abilities", List.of("Deductive Reasoning"));
        payload.put("subjects", List.of("Technology & Computing"));
        payload.put("techAreas", List.of("Software Development"));
        payload.put("softwareTools", List.of("Python"));
        return payload;
    }

    private Map<String, Object> sampleOptions() {
        Map<String, Object> options = new LinkedHashMap<>();
        options.put("occupation_count", 910);
        options.put("score_note", "Match scores are the neural network's softmax outputs.");
        options.put("interests", List.of(Map.of(
                "name", "Investigative",
                "description", "Researching, analyzing, and solving problems.")));
        options.put("skills", List.of(Map.of("name", "Programming", "category", "Essential")));
        options.put("abilities", List.of(Map.of("name", "Deductive Reasoning", "category", "Cognitive")));
        options.put("subjects", List.of(Map.of(
                "name", "Science",
                "description", "Science subject affinity.")));
        options.put("tech_areas", List.of(Map.of(
                "name", "Software Development",
                "description", "Building and maintaining software.")));
        options.put("software_tools", List.of("Python", "Git"));
        return options;
    }

    private Map<String, Object> sampleRecommendation() {
        List<Map<String, Object>> recommendations = new ArrayList<>();
        for (int index = 0; index < 5; index++) {
            Map<String, Object> rec = new LinkedHashMap<>();
            rec.put("occupation_code", String.format("15-1252.%02d", index));
            rec.put("title", index == 0 ? "Software Developers" : "Software Developer " + (index + 1));
            rec.put("score", 0.4 - index * 0.05);
            rec.put("description", "Design and develop software applications.");
            rec.put("explanation", "This occupation matches your selected skills (Programming).");
            rec.put("matching_skills", List.of("Programming"));
            rec.put("skills_to_improve", List.of("Systems Analysis"));
            rec.put("relevant_abilities", List.of("Deductive Reasoning"));
            rec.put("matching_abilities", List.of("Deductive Reasoning"));
            rec.put("matching_interests", List.of("Investigative"));
            rec.put("matching_subjects", List.of("Technology & Computing"));
            rec.put("related_software", List.of("Python", "Git"));
            recommendations.add(rec);
        }
        Map<String, Object> response = new LinkedHashMap<>();
        response.put("occupation_count", 910);
        response.put("recommendations", recommendations);
        response.put("score_note", "Match scores are the neural network's softmax outputs.");
        return response;
    }

    private JsonNode errorOf(MvcResult result) throws Exception {
        return objectMapper.readTree(result.getResponse().getContentAsString(StandardCharsets.UTF_8))
                .path("error");
    }

    private Set<String> detailFields(JsonNode error) {
        Set<String> fields = new HashSet<>();
        error.path("details").forEach(detail -> fields.add(detail.path("field").asText()));
        return fields;
    }

    private JsonNode detailFor(JsonNode error, String field) {
        for (JsonNode detail : error.path("details")) {
            String candidate = detail.path("field").asText();
            if (candidate.equals(field) || candidate.startsWith(field + "[")) {
                return detail;
            }
        }
        throw new AssertionError("Expected validation detail for field " + field + " in " + error);
    }
}
