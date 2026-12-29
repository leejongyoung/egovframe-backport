package org.egovframe.backport.portal;

import java.net.URI;
import java.util.List;
import java.util.UUID;
import java.util.concurrent.CyclicBarrier;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;

import com.jayway.jsonpath.JsonPath;
import org.egovframe.backport.portal.PortalFlowTest.Browser;
import org.junit.jupiter.api.Test;
import org.springframework.boot.builder.SpringApplicationBuilder;
import org.springframework.context.ConfigurableApplicationContext;
import org.springframework.jdbc.core.JdbcTemplate;

import static org.junit.jupiter.api.Assertions.assertEquals;

class RoleChangeTest {
    private final String password = UUID.randomUUID().toString();

    private ConfigurableApplicationContext start() {
        return new SpringApplicationBuilder(PortalApplication.class).properties(StarterBindings.defaults())
                .run("--server.address=127.0.0.1", "--server.port=0", "--portal.demoPassword=" + password);
    }

    private Browser login(ConfigurableApplicationContext app, String user, String role) throws Exception {
        String port = app.getEnvironment().getRequiredProperty("local.server.port");
        var browser = new Browser(URI.create("http://127.0.0.1:" + port));
        browser.login(user, password, role);
        return browser;
    }

    private static long submit(Browser editor) throws Exception {
        Number id = JsonPath.read(editor.post("/api/apply", "title=notice", 201).body(), "$.id");
        return id.longValue();
    }

    private static void assertUnchanged(ConfigurableApplicationContext app, List<WorkStore.Item> submitted, long id) {
        assertEquals(new WorkStore.Item(id, "notice", "editor", "PENDING"), submitted.get(0));
        assertEquals(submitted, app.getBean(WorkStore.class).list("approver", true));
        assertEquals(List.of("APPLY"), app.getBean(JdbcTemplate.class)
                .queryForList("select action from work_audit order by id", String.class));
    }

    @Test
    void removingAuthoritiesBlocksActiveSessionsEvenWithValidCsrf() throws Exception {
        try (var app = start()) {
            var editor = login(app, "editor", "EDITOR");
            var approver = login(app, "approver", "APPROVER");
            long id = submit(editor);
            var submitted = app.getBean(WorkStore.class).list("approver", true);
            String audit = "/api/requests/" + id + "/audit";
            approver.get("/api/users", 200);
            approver.get(audit, 200);

            var jdbc = app.getBean(JdbcTemplate.class);
            assertEquals(1, jdbc.update("delete from authorities where user_id = 'approver'"));
            for (String path : List.of("/api/menu", "/api/users", "/api/requests", audit)) {
                approver.get(path, 403);
            }
            approver.post("/api/approve", "id=" + id, 403);
            approver.post("/api/summary", "", 403);
            editor.get(audit, 200);

            assertEquals(1, jdbc.update("delete from authorities where user_id = 'editor'"));
            editor.get("/api/requests", 403);
            editor.get(audit, 403);
            editor.post("/api/apply", "title=revoked", 403);
            assertUnchanged(app, submitted, id);
        }
    }

    @Test
    void concurrentLogoutsInvalidateBothSessionsAndOldTokensCannotAuthorizeNewSessions() throws Exception {
        try (var app = start()) {
            var editor = login(app, "editor", "EDITOR");
            var approver = login(app, "approver", "APPROVER");
            long id = submit(editor);
            var submitted = app.getBean(WorkStore.class).list("approver", true);
            String selection = "id=" + id;
            String application = "title=second";

            var start = new CyclicBarrier(2);
            var pool = Executors.newSingleThreadExecutor();
            try {
                var other = pool.submit(() -> {
                    start.await(5, TimeUnit.SECONDS);
                    approver.logout();
                    return null;
                });
                start.await(5, TimeUnit.SECONDS);
                editor.logout();
                other.get(25, TimeUnit.SECONDS);
            } finally {
                pool.shutdownNow();
            }
            editor.redirect(editor.post("/api/apply", application, 302), "/public/login.html");
            approver.redirect(approver.post("/api/approve", selection, 302), "/public/login.html");

            // 같은 계정으로 다시 로그인한 뒤 이전 세션의 토큰만 바꿔 보내도 거부해야 한다.
            var newEditor = login(app, "editor", "EDITOR");
            var newApprover = login(app, "approver", "APPROVER");
            newEditor.post("/api/apply", application, 403, editor);
            newApprover.post("/api/approve", selection, 403, approver);
            assertUnchanged(app, submitted, id);
            newEditor.post("/api/apply", application, 201);
            newApprover.post("/api/approve", selection, 200);
        }
    }
}
