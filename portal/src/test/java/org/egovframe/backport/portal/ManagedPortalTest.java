package org.egovframe.backport.portal;

import java.net.URI;
import java.nio.file.Path;
import java.util.UUID;

import com.jayway.jsonpath.JsonPath;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;
import org.springframework.context.ConfigurableApplicationContext;

import static org.junit.jupiter.api.Assertions.assertEquals;

class ManagedPortalTest {
    private final String password = UUID.randomUUID().toString();

    private PortalFlowTest.Browser login(ConfigurableApplicationContext app, String user, String role) throws Exception {
        var browser = new PortalFlowTest.Browser(URI.create("http://127.0.0.1:"
                + app.getEnvironment().getRequiredProperty("local.server.port")));
        browser.login(user, password, role);
        return browser;
    }

    @Test
    void onlyApproverCanRenameAndRestartKeepsCodesAndRequests(@TempDir Path directory) throws Exception {
        String db = "--portal.jdbcUrl=jdbc:h2:file:" + directory.resolve("portal");
        String fields = "pending=Waiting&approved=Done";
        Number id;
        try (var app = ManagedPortal.application().run("--server.port=0", db, "--portal.demoPassword=" + password)) {
            var editor = login(app, "editor", "EDITOR");
            var approver = login(app, "approver", "APPROVER");
            editor.post("/api/codes", fields, 403);
            approver.post("/api/codes", "pending=Same&approved=Same", 400);
            assertEquals("승인 대기", JsonPath.<String>read(editor.get("/api/codes", 200).body(), "$.names.PENDING"));
            approver.post("/api/codes", fields, 200);
            assertEquals("Waiting", JsonPath.<String>read(editor.get("/api/codes", 200).body(), "$.names.PENDING"));
            id = JsonPath.read(editor.post("/api/apply", "title=Schedule", 201).body(), "$.id");
        }
        try (var app = ManagedPortal.application().run("--server.port=0", db)) {
            var approver = login(app, "approver", "APPROVER");
            assertEquals("Done", JsonPath.<String>read(approver.get("/api/codes", 200).body(), "$.names.APPROVED"));
            assertEquals("APPROVED", JsonPath.<String>read(approver.post("/api/approve", "id=" + id, 200).body(), "$.status"));
        }
        try (var app = ManagedPortal.application().run("--server.port=0", db, "--portal.paused=true")) {
            var approver = login(app, "approver", "APPROVER");
            approver.post("/api/codes", fields, 503);
            assertEquals(Boolean.FALSE, JsonPath.<Boolean>read(approver.get("/api/codes", 200).body(), "$.editable"));
        }
    }
}
