package org.egovframe.backport.portal;

import java.net.URI;
import java.net.http.HttpResponse;
import java.util.List;
import java.util.Map;
import java.util.UUID;

import com.jayway.jsonpath.JsonPath;
import org.egovframe.backport.portal.PortalFlowTest.Browser;
import org.junit.jupiter.api.Test;
import org.springframework.boot.builder.SpringApplicationBuilder;
import org.springframework.http.MediaType;
import org.springframework.jdbc.core.JdbcTemplate;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

class AvailabilityControllerTest {
    private static void rejected(HttpResponse<String> response) {
        var type = MediaType.parseMediaType(response.headers().firstValue("Content-Type").orElseThrow());
        assertTrue(MediaType.APPLICATION_JSON.isCompatibleWith(type));
        assertEquals("{\"paused\":true}", response.body());
    }

    @Test
    void pausedPortalKeepsSecurityAndReadsButRejectsAllBusinessWrites() throws Exception {
        String password = UUID.randomUUID().toString();
        try (var app = new SpringApplicationBuilder(PortalApplication.class)
                .properties(StarterBindings.defaults()).run("--server.address=127.0.0.1", "--server.port=0",
                        "--portal.paused=true", "--portal.demoPassword=" + password)) {
            URI base = URI.create("http://127.0.0.1:" + app.getEnvironment().getRequiredProperty("local.server.port"));
            var editor = new Browser(base);
            var approver = new Browser(base);
            editor.redirect(editor.get("/api/availability", 302), "/public/login.html");
            editor.login("editor", password, "EDITOR");
            approver.login("approver", password, "APPROVER");
            editor.availability(true);
            approver.availability(true);

            List<Map<String, Object>> before = JsonPath.read(editor.get("/api/requests", 200).body(), "$");
            var id = before.stream().filter(row -> "PENDING".equals(row.get("status")))
                    .findFirst().orElseThrow().get("id");
            String request = "/api/requests/" + id;
            var audit = approver.list(request + "/audit");
            byte[] workbook = editor.download("/api/requests.xlsx");
            assertTrue(workbook.length > 0);

            // 타 세션 토큰과 다른 역할의 요청은 중지 안내보다 먼저 거부해야 한다.
            editor.post("/api/apply", "title=other-token", 403, approver);
            editor.post("/api/approve", "id=" + id, 403);
            rejected(editor.post("/api/apply", "title=paused", 503));
            rejected(editor.upload(request + "/attachment", "sample.txt", new byte[]{1}, 503));
            rejected(editor.upload("/api/requests.xlsx", "requests.xlsx", workbook, 503));
            rejected(approver.post("/api/approve", "id=" + id, 503));
            rejected(approver.post("/api/summary", "", 503));

            assertEquals(before, editor.list("/api/requests"));
            assertEquals(audit, approver.list(request + "/audit"));
            editor.get(request + "/attachment", 404);
            assertEquals(0, app.getBean(JdbcTemplate.class).queryForObject("select count(*) from work_summary", Integer.class));
            approver.logout();
            editor.logout();
        }
    }
}
