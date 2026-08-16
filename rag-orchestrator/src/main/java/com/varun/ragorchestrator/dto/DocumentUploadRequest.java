package com.varun.ragorchestrator.dto;

import com.varun.ragorchestrator.entity.AccessLevel;
import io.swagger.v3.oas.annotations.media.Schema;
import lombok.Getter;
import lombok.Setter;
import org.springframework.web.multipart.MultipartFile;


@Getter
@Setter
public class DocumentUploadRequest {

    @Schema(type = "string", format = "binary")
    private MultipartFile file;

    @Schema(defaultValue = "INTERNAL")
    private AccessLevel accessLevel = AccessLevel.INTERNAL;
}
