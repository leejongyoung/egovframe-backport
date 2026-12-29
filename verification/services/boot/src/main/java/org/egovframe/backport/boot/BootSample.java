package org.egovframe.backport.boot;

import java.util.regex.Pattern;

import org.egovframe.boot.logging.EgovLoggingProperties;
import org.egovframe.rte.fdl.string.EgovStringUtil;
import org.slf4j.MDC;
import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.http.HttpStatus;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.server.ResponseStatusException;

@SpringBootApplication
public class BootSample {
    public static void main(String[] args) {
        SpringApplication.run(BootSample.class, args);
    }
}

@RestController
class PropertyController {
    private static final Pattern COLUMN = Pattern.compile("\\p{L}[\\p{L}0-9]*(?:_\\p{L}[\\p{L}0-9]*)*");
    private final String traceKey;

    PropertyController(EgovLoggingProperties logging) {
        traceKey = logging.getTrace().getTraceIdKey();
    }

    record PropertyName(String property, String requestId) {}

    @GetMapping("/api/property")
    PropertyName property(@RequestParam("column") String column) {
        if (column.length() > 64 || !COLUMN.matcher(column).matches()) {
            throw new ResponseStatusException(HttpStatus.BAD_REQUEST);
        }
        return new PropertyName(EgovStringUtil.convertToCamelCase(column), MDC.get(traceKey));
    }
}
