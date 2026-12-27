package com.mllab.backend.web;

import com.mllab.backend.client.AiServiceClient;
import com.mllab.backend.client.AiServiceException;
import java.util.LinkedHashMap;
import java.util.Map;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/api/system")
public class SystemController {

    private final AiServiceClient aiServiceClient;

    public SystemController(AiServiceClient aiServiceClient) {
        this.aiServiceClient = aiServiceClient;
    }

    @GetMapping("/health")
    public Map<String, Object> health() {
        Map<String, Object> response = new LinkedHashMap<>();
        response.put("service", "ml-final-lab-backend");
        try {
            Map<String, Object> ai = aiServiceClient.health();
            response.put("status", "ok");
            response.put("ai_service_reachable", true);
            response.put("ai", ai);
        } catch (AiServiceException ex) {
            response.put("status", "degraded");
            response.put("ai_service_reachable", false);
            response.put("ai", Map.of("error", ex.getMessage()));
        }
        return response;
    }

    @GetMapping("/model-info")
    public Map<String, Object> modelInfo() {
        return aiServiceClient.modelInfo();
    }
}
