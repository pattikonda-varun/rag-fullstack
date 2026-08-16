package com.varun.ragorchestrator.dto;

import jakarta.validation.constraints.NotBlank;
import lombok.Getter;
import lombok.Setter;


@Getter
@Setter
public class QueryRequest {

    @NotBlank(message = "Question is required")
    private String question;
}
