package com.varun.ragorchestrator;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.scheduling.annotation.EnableAsync;


@SpringBootApplication
@EnableAsync
public class RagOrchestratorApplication {

    public static void main(String[] args) {
        SpringApplication.run(RagOrchestratorApplication.class, args);
    }

}
