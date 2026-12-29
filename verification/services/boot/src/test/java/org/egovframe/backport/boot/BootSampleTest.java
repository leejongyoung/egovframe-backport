package org.egovframe.backport.boot;

import com.fasterxml.jackson.databind.JsonNode;
import org.egovframe.boot.logging.filter.EgovTraceLoggingFilter;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.SpringBootVersion;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.web.client.TestRestTemplate;
import org.springframework.boot.test.web.server.LocalServerPort;
import org.springframework.boot.web.servlet.FilterRegistrationBean;
import org.springframework.http.HttpStatus;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;

import static org.junit.jupiter.api.Assertions.*;

@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT,
        useMainMethod = SpringBootTest.UseMainMethod.ALWAYS)
class BootSampleTest {
    @LocalServerPort
    private int port;

    private final TestRestTemplate client = new TestRestTemplate();

    private ResponseEntity<JsonNode> convert(String column) {
        return client.getForEntity("http://127.0.0.1:" + port + "/api/property?column={column}",
                JsonNode.class, column);
    }

    @Test
    void convertsKoreanColumn() {
        assertEquals("3.5.16", SpringBootVersion.getVersion());
        var response = convert("게시판_POST_ID");
        assertEquals(HttpStatus.OK, response.getStatusCode());
        assertTrue(MediaType.APPLICATION_JSON.isCompatibleWith(response.getHeaders().getContentType()));
        assertEquals("게시판PostId", response.getBody().path("property").asText());
    }

    @Test
    void assignsSeparateRequestIds(@Autowired FilterRegistrationBean<EgovTraceLoggingFilter> filter) {
        assertTrue(filter.isEnabled());
        var first = convert("USER_ID");
        var second = convert("USER_ID");
        for (var response : java.util.List.of(first, second)) {
            assertEquals(HttpStatus.OK, response.getStatusCode());
            assertEquals("userId", response.getBody().path("property").asText());
            assertTrue(response.getBody().path("requestId").asText().matches("[0-9a-f]{32}"));
        }
        assertNotEquals(first.getBody().get("requestId"), second.getBody().get("requestId"));
    }

    @Test
    void rejectsEmptyColumnSegment() {
        assertEquals(HttpStatus.BAD_REQUEST, convert("USER__ID").getStatusCode());
    }
}
