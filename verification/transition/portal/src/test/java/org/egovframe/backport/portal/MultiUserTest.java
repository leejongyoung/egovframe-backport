package org.egovframe.backport.portal;

import java.net.URI;
import java.net.URLEncoder;
import java.util.List;
import java.util.Map;
import java.util.UUID;
import java.util.concurrent.CyclicBarrier;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;

import com.jayway.jsonpath.JsonPath;
import org.egovframe.backport.portal.PortalFlowTest.Browser;
import org.junit.jupiter.api.Test;
import org.springframework.boot.builder.SpringApplicationBuilder;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.security.crypto.password.PasswordEncoder;

import static java.nio.charset.StandardCharsets.UTF_8;
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertInstanceOf;
import static org.junit.jupiter.api.Assertions.assertNotEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

class MultiUserTest {
    private static Map<String, Object> submit(CyclicBarrier start, Browser browser, String owner, String title)
            throws Exception {
        // 두 신청자가 같은 전송 키를 써도 각자의 신청으로 접수되어야 한다.
        String form = "requestKey=notice-1&title=" + URLEncoder.encode(title, UTF_8);
        start.await(5, TimeUnit.SECONDS);
        Map<String, Object> item = JsonPath.read(browser.post("/api/apply", form, 201).body(), "$");
        Number id = assertInstanceOf(Number.class, item.get("id"));
        assertEquals(Map.of("id", id, "owner", owner, "title", title, "status", "PENDING"), item);
        return item;
    }

    @Test
    void concurrentEditorsKeepSeparateSessionsAndOnlyApproverSeesBothApplications() throws Exception {
        String password = UUID.randomUUID().toString();
        String branchPassword = UUID.randomUUID().toString();
        try (var app = new SpringApplicationBuilder(PortalApplication.class)
                .properties(StarterBindings.defaults()).run("--server.address=127.0.0.1", "--server.port=0",
                        "--portal.demoPassword=" + password)) {
            // 이 시험의 내장 DB에만 두 번째 신청자를 등록한다.
            var jdbc = app.getBean(JdbcTemplate.class);
            jdbc.update("insert into users (user_id, password, enabled) values ('branch', ?, true)",
                    app.getBean(PasswordEncoder.class).encode(branchPassword));
            jdbc.update("insert into authorities (user_id, authority) values ('branch', 'ROLE_EDITOR')");

            URI base = URI.create("http://127.0.0.1:" + app.getEnvironment().getRequiredProperty("local.server.port"));
            var editor = new Browser(base);
            var branch = new Browser(base);
            var approver = new Browser(base);
            editor.login("editor", password, "EDITOR");
            branch.login("branch", branchPassword, "EDITOR");
            approver.login("approver", password, "APPROVER");

            var initial = editor.list("/api/requests");
            assertEquals(initial, approver.list("/api/requests"));
            editor.post("/api/apply", "title=wrong-token", 403, branch);
            branch.post("/api/apply", "title=wrong-token", 403, editor);
            assertEquals(initial, approver.list("/api/requests"));

            var start = new CyclicBarrier(2);
            var pool = Executors.newSingleThreadExecutor();
            Map<String, Object> first;
            Map<String, Object> second;
            try {
                var other = pool.submit(() -> submit(start, branch, "branch", "분관 개관 시간 변경"));
                first = submit(start, editor, "editor", "본관 열람실 점검");
                second = other.get(15, TimeUnit.SECONDS);
            } finally {
                pool.shutdownNow();
            }
            assertNotEquals(first.get("id"), second.get("id"));
            var mine = editor.list("/api/requests");
            assertEquals(first, mine.get(0));
            assertEquals(initial, mine.subList(1, mine.size()));
            assertEquals(List.of(second), branch.list("/api/requests"));
            var all = approver.list("/api/requests");
            assertTrue(all.subList(0, 2).containsAll(List.of(first, second)));
            assertEquals(initial, all.subList(2, all.size()));

            editor.logout();
            String selection = "id=" + second.get("id");
            branch.post("/api/approve", selection, 403);
            approver.post("/api/approve", selection, 403, branch);
            assertEquals(List.of(second), branch.list("/api/requests"));
            approver.post("/api/approve", selection, 200);
            var approved = Map.of("id", second.get("id"), "owner", "branch", "title", second.get("title"),
                    "status", "APPROVED");
            assertEquals(List.of(approved), branch.list("/api/requests"));
            assertTrue(approver.list("/api/requests").containsAll(List.of(first, approved)));
        }
    }
}
