package org.egovframe.backport.portal;

import static java.nio.charset.StandardCharsets.UTF_8;
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertInstanceOf;
import static org.junit.jupiter.api.Assertions.assertTrue;

import com.jayway.jsonpath.JsonPath;
import java.net.CookieManager;
import java.net.URI;
import java.net.URLEncoder;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;
import java.util.List;
import java.util.Map;
import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.springframework.boot.SpringBootVersion;
import org.springframework.boot.builder.SpringApplicationBuilder;

class PortalFlowTest {
    @Test
    void editorSubmitsAndSeesApprovalFromIndependentApproverSession() throws Exception {
        String password = UUID.randomUUID().toString();
        try (var app = new SpringApplicationBuilder(PortalApplication.class)
                .properties(StarterBindings.defaults()).run("--server.address=127.0.0.1", "--server.port=0",
                        "--portal.demoPassword=" + password)) {
            URI base = URI.create("http://127.0.0.1:" + app.getEnvironment().getRequiredProperty("local.server.port"));
            var editor = new Browser(base);
            var approver = new Browser(base);
            editor.login("editor", password, "EDITOR");
            approver.login("approver", password, "APPROVER");
            editor.availability(false);
            assertEquals("승인 대기", JsonPath.<String>read(editor.get("/api/codes", 200).body(), "$.names.PENDING"));
            assertEquals(Boolean.FALSE, JsonPath.<Boolean>read(approver.get("/api/codes", 200).body(), "$.editable"));
            assertEquals(List.of("home", "board", "requests"), editor.list("/api/menu"));
            assertEquals(List.of("home", "board", "requests", "users"), approver.list("/api/menu"));
            editor.get("/api/users", 403);
            assertTrue(approver.list("/api/users").containsAll(List.of(
                    Map.of("username", "editor", "role", "EDITOR"),
                    Map.of("username", "approver", "role", "APPROVER"))));

            String title = "자료 열람 + 수정 & 승인";
            String fields = "title=" + URLEncoder.encode(title, UTF_8);
            approver.post("/api/apply", fields, 403);
            Map<String, Object> submitted = JsonPath.read(editor.post("/api/apply", fields, 201).body(), "$");
            Number id = assertInstanceOf(Number.class, submitted.get("id"));
            var pending = Map.of("id", id, "title", title, "owner", "editor", "status", "PENDING");
            assertEquals(pending, submitted);
            String selection = "id=" + id;
            editor.post("/api/approve", selection, 403);
            assertTrue(approver.list("/api/requests").contains(pending));

            var approved = Map.of("id", id, "title", title, "owner", "editor", "status", "APPROVED");
            Map<String, Object> result = JsonPath.read(approver.post("/api/approve", selection, 200).body(), "$");
            assertEquals(approved, result);
            approver.post("/api/approve", selection, 409);
            approver.logout();
            assertTrue(editor.list("/api/requests").contains(approved));
            editor.logout();
        }
    }

    static final class Browser {
        private static final Duration TIMEOUT = Duration.ofSeconds(10);
        private final URI base;
        private final HttpClient client = HttpClient.newBuilder().cookieHandler(new CookieManager())
                .proxy(HttpClient.Builder.NO_PROXY).followRedirects(HttpClient.Redirect.NEVER)
                .connectTimeout(TIMEOUT).build();
        private String csrf;

        Browser(URI base) {
            this.base = base;
        }

        void login(String username, String password, String role) throws Exception {
            redirect(get("/api/me", 302), "/public/login.html");
            refreshCsrf();
            redirect(post("/loginProcess", "username=" + username + "&password=" + password, 302), "/");
            Map<String, Object> me = JsonPath.read(get("/api/me", 200).body(), "$");
            assertEquals(username, me.get("username"));
            assertEquals(role, me.get("role"));
            assertEquals(SpringBootVersion.getVersion(), me.get("boot"));
            // 로그인 전 토큰은 폐기된다. 이후 권한 거부와 성공 요청은 같은 새 토큰으로 보낸다.
            refreshCsrf();
        }

        private void refreshCsrf() throws Exception {
            csrf = JsonPath.read(get("/public/csrf", 200).body(), "$.token");
        }

        void logout() throws Exception {
            redirect(post("/logout", "", 302), "/public/login.html");
            redirect(get("/api/me", 302), "/public/login.html");
        }

        void redirect(HttpResponse<String> response, String target) {
            assertEquals(base.resolve(target), base.resolve(response.headers().firstValue("Location").orElseThrow()));
        }

        void availability(boolean paused) throws Exception {
            assertEquals("{\"paused\":" + paused + "}", get("/api/availability", 200).body());
        }

        List<?> list(String path) throws Exception {
            return JsonPath.read(get(path, 200).body(), "$");
        }

        HttpResponse<String> get(String path, int expected) throws Exception {
            return send(HttpRequest.newBuilder(base.resolve(path)), expected);
        }

        HttpResponse<String> post(String path, String fields, int expected) throws Exception {
            return post(path, fields, expected, this);
        }

        HttpResponse<String> post(String path, String fields, int expected, Browser tokenSource) throws Exception {
            String form = "_csrf=" + URLEncoder.encode(tokenSource.csrf, UTF_8)
                    + (fields.isEmpty() ? "" : "&" + fields);
            return send(HttpRequest.newBuilder(base.resolve(path))
                    .header("Content-Type", "application/x-www-form-urlencoded;charset=UTF-8")
                    .POST(HttpRequest.BodyPublishers.ofString(form)), expected);
        }

        byte[] download(String path) throws Exception {
            return send(HttpRequest.newBuilder(base.resolve(path)), 200, HttpResponse.BodyHandlers.ofByteArray()).body();
        }

        HttpResponse<String> upload(String path, String filename, byte[] bytes, int expected) throws Exception {
            String boundary = UUID.randomUUID().toString();
            String header = "--" + boundary + "\r\nContent-Disposition: form-data; name=\"file\"; filename=\""
                    + filename + "\"\r\nContent-Type: application/octet-stream\r\n\r\n";
            return send(HttpRequest.newBuilder(base.resolve(path))
                    .header("X-CSRF-TOKEN", csrf)
                    .header("Content-Type", "multipart/form-data; boundary=" + boundary)
                    .POST(HttpRequest.BodyPublishers.concat(HttpRequest.BodyPublishers.ofString(header),
                            HttpRequest.BodyPublishers.ofByteArray(bytes),
                            HttpRequest.BodyPublishers.ofString("\r\n--" + boundary + "--\r\n"))), expected);
        }

        private HttpResponse<String> send(HttpRequest.Builder builder, int expected) throws Exception {
            return send(builder, expected, HttpResponse.BodyHandlers.ofString(UTF_8));
        }

        private <T> HttpResponse<T> send(HttpRequest.Builder builder, int expected,
                                         HttpResponse.BodyHandler<T> handler) throws Exception {
            var request = builder.timeout(TIMEOUT).build();
            var response = client.send(request, handler);
            assertEquals(expected, response.statusCode(), () -> request.method() + " " + request.uri().getPath());
            return response;
        }
    }
}
