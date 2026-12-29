package org.egovframe.backport.portal;

import java.time.LocalDate;
import java.time.LocalDateTime;
import java.time.OffsetDateTime;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.UUID;

import com.jayway.jsonpath.JsonPath;
import jakarta.servlet.Filter;
import org.junit.jupiter.api.AfterAll;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.TestInstance;
import org.springframework.boot.SpringBootVersion;
import org.springframework.boot.builder.SpringApplicationBuilder;
import org.springframework.context.ConfigurableApplicationContext;
import org.springframework.http.HttpHeaders;
import org.springframework.http.MediaType;
import org.springframework.mock.web.MockHttpServletResponse;
import org.springframework.mock.web.MockHttpSession;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.web.servlet.RequestBuilder;
import org.springframework.test.web.servlet.setup.MockMvcBuilders;
import org.springframework.web.context.WebApplicationContext;

import static java.nio.charset.StandardCharsets.UTF_8;
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertInstanceOf;
import static org.junit.jupiter.api.Assertions.assertTrue;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.content;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.redirectedUrl;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@TestInstance(TestInstance.Lifecycle.PER_CLASS)
class PortalErrorsTest {
    private final String password = UUID.randomUUID().toString();
    private final ConfigurableApplicationContext context = new SpringApplicationBuilder(PortalApplication.class)
            .properties(StarterBindings.defaults()).run("--server.port=0", "--portal.demoPassword=" + password);
    private final MockMvc mvc = MockMvcBuilders.webAppContextSetup((WebApplicationContext) context)
            .addFilters(context.getBean("springSecurityFilterChain", Filter.class)).build();

    @AfterAll
    void close() {
        context.close();
    }

    // Jackson 2·3의 실제 MVC 응답을 앱 DTO로 역직렬화하지 않고 소비자가 읽는 JSON으로 비교한다.
    private Object json(RequestBuilder request, int expected) throws Exception {
        var response = mvc.perform(request).andExpect(status().is(expected))
                .andExpect(content().contentTypeCompatibleWith(MediaType.APPLICATION_JSON))
                .andReturn().getResponse();
        return JsonPath.read(response.getContentAsString(UTF_8), "$");
    }

    private String csrf(MockHttpSession session) throws Exception {
        var body = assertInstanceOf(Map.class, json(get("/public/csrf").session(session), 200));
        assertEquals(Set.of("token"), body.keySet());
        String token = assertInstanceOf(String.class, body.get("token"));
        assertFalse(token.isBlank());
        return token;
    }

    private MockHttpSession login(String username) throws Exception {
        var session = new MockHttpSession();
        var request = mvc.perform(post("/loginProcess").session(session).param("_csrf", csrf(session))
                        .param("username", username).param("password", password))
                .andExpect(redirectedUrl("/")).andReturn().getRequest();
        return (MockHttpSession) request.getSession(false);
    }

    @Test
    void sessionAndNoticesKeepTheirPublicJsonFields() throws Exception {
        var editor = login("editor");
        assertEquals(Map.of("username", "editor", "role", "EDITOR", "boot", SpringBootVersion.getVersion()),
                json(get("/api/me").session(editor), 200));
        var notices = assertInstanceOf(List.class, json(get("/api/board").session(editor), 200));
        assertFalse(notices.isEmpty());
        for (var value : notices) {
            var notice = assertInstanceOf(Map.class, value);
            assertEquals(Set.of("title", "date", "category", "body"), notice.keySet());
            LocalDate.parse(assertInstanceOf(String.class, notice.get("date")));
            for (String field : List.of("title", "category", "body")) {
                assertFalse(assertInstanceOf(String.class, notice.get(field)).isBlank(), field);
            }
        }
    }

    @Test
    void requestAndAuditKeepUnicodeAndIntegralIdsWithoutExposingTheRetryKey() throws Exception {
        var editor = login("editor");
        String title = "민원 \"안내\" \\ 자료 𠮷";
        var item = assertInstanceOf(Map.class, json(post("/api/apply").session(editor)
                .param("_csrf", csrf(editor)).param("title", title).param("requestKey", "contract-41"), 201));
        Number id = assertInstanceOf(Number.class, item.get("id"));
        assertTrue((id instanceof Integer || id instanceof Long) && id.longValue() > 0);
        assertEquals(Map.of("id", id, "title", title, "owner", "editor", "status", "PENDING"), item);
        var requests = assertInstanceOf(List.class, json(get("/api/requests").session(editor), 200));
        assertTrue(requests.contains(item));

        var audit = assertInstanceOf(List.class, json(get("/api/requests/{id}/audit", id).session(editor), 200));
        assertEquals(1, audit.size());
        var entry = assertInstanceOf(Map.class, audit.get(0));
        LocalDateTime.parse(assertInstanceOf(String.class, entry.remove("createdAt")));
        assertEquals(Map.of("actor", "editor", "action", "APPLY"), entry);
    }

    @Test
    void forbiddenSummaryAndMissingAuditUseFlatProblemDetails() throws Exception {
        var editor = login("editor");
        var forbidden = mvc.perform(post("/api/summary").session(editor).param("_csrf", csrf(editor)))
                .andReturn().getResponse();
        problem(forbidden, 403, "/api/summary", "Forbidden", "이 작업을 수행할 권한이 없습니다.");

        String path = "/api/requests/" + Long.MAX_VALUE + "/audit";
        var missing = mvc.perform(get(path).session(editor)).andReturn().getResponse();
        problem(missing, 404, path, "Not Found", "Not Found");
    }

    @Test
    void invalidTitleDoesNotEchoInputOrQuery() throws Exception {
        var editor = login("editor");
        var response = mvc.perform(post("/api/apply?title=private").session(editor)
                        .param("_csrf", csrf(editor)).param("title", "비공개 신청"))
                .andReturn().getResponse();
        problem(response, 400, "/api/apply", "Bad Request", "신청 제목 또는 승인 번호를 확인해 주세요.");
    }

    @Test
    void wrongMethodKeepsAllowAndExplicitType() throws Exception {
        var response = mvc.perform(get("/api/apply").session(login("editor"))).andReturn().getResponse();
        problem(response, 405, "/api/apply", "Method Not Allowed",
                "The request method is not supported for this resource.");
        assertEquals("POST", response.getHeader(HttpHeaders.ALLOW));
    }

    @Test
    void unavailableRequestIsAConflictNotAnInputError() throws Exception {
        var approver = login("approver");
        var response = mvc.perform(post("/api/approve").session(approver).param("_csrf", csrf(approver))
                        .param("id", Long.toString(Long.MAX_VALUE))).andReturn().getResponse();
        problem(response, 409, "/api/approve", "Conflict", "승인할 수 없는 신청입니다.");
    }

    private static void problem(MockHttpServletResponse response, int status, String path, String title, String detail)
            throws Exception {
        assertEquals(status, response.getStatus());
        assertEquals(MediaType.APPLICATION_PROBLEM_JSON_VALUE, response.getContentType());
        Map<String, Object> body = JsonPath.read(response.getContentAsString(UTF_8), "$");
        OffsetDateTime.parse(assertInstanceOf(String.class, body.remove("timestamp")));
        assertEquals(Map.of("type", "about:blank", "status", status, "instance", path,
                "title", title, "detail", detail), body);
    }
}
