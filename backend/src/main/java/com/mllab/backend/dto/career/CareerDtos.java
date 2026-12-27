package com.mllab.backend.dto.career;

import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;
import jakarta.validation.constraints.Size;
import java.util.List;

public final class CareerDtos {

    private CareerDtos() {
    }

    public record CareerProfileRequest(
            @NotNull(message = "must not be null")
            @Size(max = 6, message = "must contain at most 6 interests")
            List<@NotBlank(message = "must not be blank") String> interests,
            @NotNull(message = "must not be null")
            @Size(max = 35, message = "must contain at most 35 skills")
            List<@NotBlank(message = "must not be blank") String> skills,
            @NotNull(message = "must not be null")
            @Size(max = 52, message = "must contain at most 52 abilities")
            List<@NotBlank(message = "must not be blank") String> abilities,
            @NotNull(message = "must not be null")
            @Size(max = 8, message = "must contain at most 8 subjects")
            List<@NotBlank(message = "must not be blank") String> subjects,
            @NotNull(message = "must not be null")
            @Size(max = 9, message = "must contain at most 9 tech areas")
            List<@NotBlank(message = "must not be blank") String> techAreas,
            @Size(max = 77, message = "must contain at most 77 software tools")
            List<@NotBlank(message = "must not be blank") String> softwareTools) {
    }
}
