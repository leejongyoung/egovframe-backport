package org.egovframe.backport.auth;

import java.io.IOException;
import java.net.CookieManager;
import java.net.URI;
import java.net.URLEncoder;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;
import java.util.UUID;

import org.junit.jupiter.api.BeforeAll;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.boot.SpringBootVersion;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.context.annotation.Bean;
import org.springframework.core.SpringVersion;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.core.userdetails.User;
import org.springframework.security.core.userdetails.UserDetailsService;
import org.springframework.security.crypto.password.PasswordEncoder;
import org.springframework.security.provisioning.InMemoryUserDetailsManager;
import org.springframework.security.web.SecurityFilterChain;
import org.springframework.test.annotation.DirtiesContext;
import org.springframework.web.servlet.DispatcherServlet;

import static java.nio.charset.StandardCharsets.UTF_8;
import static org.junit.jupiter.api.Assertions.assertEquals;

@SpringBootTest(classes = {DraftApplication.class, DraftLoginTest.Accounts.class},
        webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT, properties = "server.address=127.0.0.1")
@DirtiesContext
class DraftLoginTest {
    private static final String READER_PASSWORD = UUID.randomUUID().toString();
    private static final String WRITER_PASSWORD = UUID.randomUUID().toString();
    private static final String CHANGE = "변경 신청서";
    private static final Duration TIMEOUT = Duration.ofSeconds(5);

    @TestConfiguration(proxyBeanMethods = false)
    static class Accounts {
        @Bean
        UserDetailsService accounts(PasswordEncoder encoder) {
            return new InMemoryUserDetailsManager(
                    User.withUsername("reader").password(encoder.encode(READER_PASSWORD)).roles("READER").build(),
                    User.withUsername("writer").password(encoder.encode(WRITER_PASSWORD)).roles("READER", "WRITER").build());
        }
    }

    @BeforeAll
    static void checkRuntime() {
        String boot = System.getProperty("boot.version");
        assertEquals(boot, SpringBootVersion.getVersion());
        record Versions(String framework, String security) {}
        Versions expected = switch (boot) {
            case "3.5.16" -> new Versions("6.2.19", "6.5.11");
            case "4.1.3" -> new Versions("7.0.11", "7.1.3");
            case "4.1.4" -> new Versions("7.0.12", "7.1.4");
            default -> throw new AssertionError("비교 대상이 아닌 Boot 버전");
        };
        assertEquals(expected.framework(), SpringVersion.getVersion());
        assertEquals(expected.framework(), DispatcherServlet.class.getPackage().getImplementationVersion());
        for (Class<?> type : new Class<?>[] {User.class, HttpSecurity.class, SecurityFilterChain.class}) {
            assertEquals(expected.security(), type.getPackage().getImplementationVersion(), type.getName());
        }
        System.out.printf("auth-runtime boot=%s framework=%s security=%s%n", SpringBootVersion.getVersion(),
                SpringVersion.getVersion(), User.class.getPackage().getImplementationVersion());
    }

    @Value("http://127.0.0.1:${local.server.port}")
    private URI base;

    @Test
    void readerCanReadButCannotChangeDraft() throws Exception {
        var reader = new Browser();
        reader.login("reader", READER_PASSWORD);
        reader.save(CHANGE, 403);
        assertEquals("reader: 제목 없음", reader.content("/draft"));
        // 거부된 요청과 같은 토큰으로 로그아웃해 세션과 CSRF 토큰의 유효성을 확인한다.
        reader.logout();
    }

    @Test
    void writerCanSaveAndReopenDraft() throws Exception {
        var writer = new Browser();
        writer.login("writer", WRITER_PASSWORD);
        writer.save(CHANGE, 204);
        assertEquals("writer: 변경 신청서", writer.content("/draft"));
        writer.logout();
        // 쿠키 저장소를 그대로 두고 다시 로그인해도 이전 제목은 없어야 한다.
        writer.login("writer", WRITER_PASSWORD);
        writer.logout();
    }

    @Test
    void sameWriterKeepsIndependentDraftsInTwoSessions() throws Exception {
        var first = new Browser();
        var second = new Browser();
        first.login("writer", WRITER_PASSWORD);
        first.save(CHANGE, 204);
        second.login("writer", WRITER_PASSWORD);
        second.save("취소 + 재신청", 204);
        assertEquals("writer: 변경 신청서", first.content("/draft"));
        assertEquals("writer: 취소 + 재신청", second.content("/draft"));
        first.logout();
        assertEquals("writer: 취소 + 재신청", second.content("/draft"));
        second.logout();
    }

    @Test
    void readerAfterWriterLogoutStartsWithoutTitleOrWriteAccess() throws Exception {
        var browser = new Browser();
        browser.login("writer", WRITER_PASSWORD);
        browser.save(CHANGE, 204);
        assertEquals("writer: 변경 신청서", browser.content("/draft"));
        browser.logout();
        browser.login("reader", READER_PASSWORD);
        browser.save("열람용", 403);
        assertEquals("reader: 제목 없음", browser.content("/draft"));
        browser.logout();
    }

    private final class Browser {
        private final HttpClient client = HttpClient.newBuilder().cookieHandler(new CookieManager())
                .proxy(HttpClient.Builder.NO_PROXY).followRedirects(HttpClient.Redirect.NEVER)
                .connectTimeout(TIMEOUT).build();
        private String csrf;

        void login(String name, String password) throws Exception {
            redirect(get("/draft"), "/login");
            redirect(post("/login", content("/csrf"), "username=" + name + "&password=" + password), "/draft");
            assertEquals(name + ": 제목 없음", content("/draft"));
            csrf = content("/csrf");
        }

        void save(String title, int expectedStatus) throws IOException, InterruptedException {
            String fields = "title=" + URLEncoder.encode(title, UTF_8);
            assertEquals(expectedStatus, post("/draft", csrf, fields).statusCode());
        }

        void logout() throws Exception {
            redirect(post("/logout", csrf, ""), "/login?logout");
            redirect(get("/draft"), "/login");
        }

        private void redirect(HttpResponse<String> response, String target) {
            assertEquals(302, response.statusCode());
            assertEquals(base.resolve(target), base.resolve(response.headers().firstValue("Location").orElseThrow()));
        }

        String content(String path) throws IOException, InterruptedException {
            var response = get(path);
            assertEquals(200, response.statusCode());
            return response.body();
        }

        private HttpResponse<String> get(String path) throws IOException, InterruptedException {
            var request = HttpRequest.newBuilder(base.resolve(path)).timeout(TIMEOUT).build();
            return client.send(request, HttpResponse.BodyHandlers.ofString(UTF_8));
        }

        private HttpResponse<String> post(String path, String token, String fields)
                throws IOException, InterruptedException {
            var request = HttpRequest.newBuilder(base.resolve(path)).timeout(TIMEOUT)
                    .header("Content-Type", "application/x-www-form-urlencoded;charset=UTF-8")
                    .header("X-CSRF-TOKEN", token).POST(HttpRequest.BodyPublishers.ofString(fields)).build();
            return client.send(request, HttpResponse.BodyHandlers.ofString(UTF_8));
        }
    }
}
