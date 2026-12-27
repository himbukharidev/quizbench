package com.mllab.backend.web;

import com.mllab.backend.dto.career.CareerDtos.CareerProfileRequest;
import com.mllab.backend.service.CareerService;
import jakarta.validation.Valid;
import java.util.Map;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/api/career")
public class CareerController {

    private final CareerService careerService;

    public CareerController(CareerService careerService) {
        this.careerService = careerService;
    }

    @GetMapping("/options")
    public Map<String, Object> options() {
        return careerService.options();
    }

    @PostMapping("/recommend")
    public Map<String, Object> recommend(@Valid @RequestBody CareerProfileRequest request) {
        return careerService.recommend(request);
    }
}
