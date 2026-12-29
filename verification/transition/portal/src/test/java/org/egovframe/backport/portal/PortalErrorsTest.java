package org.egovframe.backport.portal;

import java.time.OffsetDateTime;
import java.util.Map;
import java.util.UUID;

import com.jayway.jsonpath.JsonPath;
import jakarta.servlet.Filter;
import org.junit.jupiter.api.AfterAll;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.TestInstance;
import org.springframework.boot.builder.SpringApplicationBuilder;
import org.springframework.context.ConfigurableApplicationContext;
import org.springframework.http.HttpHeaders;
import org.springframework.http.MediaType;
import org.springframework.mock.web.MockHttpServletResponse;
import org.springframework.mock.web.MockHttpSession;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.web.servlet.setup.MockMvcBuilders;
import org.springframework.web.context.WebApplicationContext;

import static java.nio.charset.StandardCharsets.UTF_8;
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertInstanceOf;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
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

    private String csrf(MockHttpSession session) throws Exception {
        var response = mvc.perform(get("/public/csrf").session(session)).andExpect(status().isOk())
                .andReturn().getResponse();
        return JsonPath.read(response.getContentAsString(UTF_8), "$.token");
    }

    private MockHttpSession login(String username) throws Exception {
        var session = new MockHttpSession();
        var request = mvc.perform(post("/loginProcess").session(session).param("_csrf", csrf(session))
                        .param("username", username).param("password", password))
                .andExpect(redirectedUrl("/")).andReturn().getRequest();
        return (MockHttpSession) request.getSession(false);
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
