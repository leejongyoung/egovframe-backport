package org.egovframe.backport.portal;

import java.util.List;
import java.util.Map;
import java.util.UUID;

import com.jayway.jsonpath.JsonPath;
import jakarta.servlet.Filter;
import org.junit.jupiter.api.AfterAll;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.TestInstance;
import org.springframework.boot.builder.SpringApplicationBuilder;
import org.springframework.context.ConfigurableApplicationContext;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.mock.web.MockHttpSession;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.web.servlet.setup.MockMvcBuilders;
import org.springframework.web.context.WebApplicationContext;

import static java.nio.charset.StandardCharsets.UTF_8;
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.redirectedUrl;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@TestInstance(TestInstance.Lifecycle.PER_CLASS)
class PortalControllerTest {
    private final String password = UUID.randomUUID().toString();
    private final ConfigurableApplicationContext context = new SpringApplicationBuilder(PortalApplication.class)
            .properties(StarterBindings.defaults()).run("--server.port=0", "--portal.demoPassword=" + password);
    private final MockMvc mvc = MockMvcBuilders.webAppContextSetup((WebApplicationContext) context)
            .addFilters(context.getBean("springSecurityFilterChain", Filter.class)).build();
    private final WorkStore store = context.getBean(WorkStore.class);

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

    private List<?> list(MockHttpSession session, String path) throws Exception {
        var response = mvc.perform(get(path).session(session)).andExpect(status().isOk()).andReturn().getResponse();
        return JsonPath.read(response.getContentAsString(UTF_8), "$");
    }

    @Test
    void reassignmentRevokesOldMenuAndActionsUntilNextLogin() throws Exception {
        var editor = login("editor");
        assertEquals(List.of("home", "board", "requests"), list(editor, "/api/menu"));
        var jdbc = context.getBean(JdbcTemplate.class);
        var before = store.list("editor", false);
        jdbc.update("update authorities set authority = 'ROLE_APPROVER' where user_id = 'editor'");
        try {
            mvc.perform(get("/api/menu").session(editor)).andExpect(status().isForbidden());
            mvc.perform(post("/api/apply").session(editor).param("_csrf", csrf(editor)).param("title", "접수 시간 변경"))
                    .andExpect(status().isForbidden());
            assertEquals(before, store.list("editor", false));

            var reassigned = login("editor");
            assertEquals(List.of("home", "board", "requests", "users"), list(reassigned, "/api/menu"));
            assertTrue(list(reassigned, "/api/users").contains(Map.of("username", "editor", "role", "APPROVER")));
        } finally {
            jdbc.update("update authorities set authority = 'ROLE_EDITOR' where user_id = 'editor'");
        }
    }

    @Test
    void applicantsCannotChooseAnotherOwnerOrWidenTheirReadScope() throws Exception {
        var other = store.apply("branch", "분관 어린이 자료실 이용 안내");
        var editor = login("editor");
        String title = "가".repeat(80);
        var response = mvc.perform(post("/api/apply").session(editor).param("_csrf", csrf(editor))
                        .param("owner", "branch").param("title", "　" + title + " "))
                .andExpect(status().isCreated()).andReturn().getResponse();
        Map<String, Object> item = JsonPath.read(response.getContentAsString(UTF_8), "$");
        assertEquals("editor", item.get("owner"));
        assertEquals(title, item.get("title"));
        var mine = list(editor, "/api/requests?username=branch&approver=true");
        assertTrue(mine.contains(item));
        var foreign = Map.of("id", Math.toIntExact(other.id()), "owner", other.owner(),
                "title", other.title(), "status", other.status());
        assertFalse(mine.contains(foreign));
        assertTrue(list(login("approver"), "/api/requests").contains(foreign));
    }

    @Test
    void retryCannotReplaceTheOriginalApplicationEvenAfterApproval() throws Exception {
        var editor = login("editor");
        var token = csrf(editor);
        String key = UUID.randomUUID().toString();
        var result = mvc.perform(post("/api/apply").session(editor).param("_csrf", token)
                        .param("title", "예약 일정 변경").param("requestKey", key))
                .andExpect(status().isCreated()).andReturn().getResponse();
        Number id = JsonPath.read(result.getContentAsString(UTF_8), "$.id");
        store.approve(id.longValue(), "approver");
        var before = store.list("editor", false);
        mvc.perform(post("/api/apply").session(editor).param("_csrf", token)
                        .param("title", "다른 내용").param("requestKey", key))
                .andExpect(status().isConflict());
        for (var invalid : List.of("", "키 공백", "a".repeat(65))) {
            mvc.perform(post("/api/apply").session(editor).param("_csrf", token)
                            .param("title", "공고").param("requestKey", invalid))
                    .andExpect(status().isBadRequest());
        }
        mvc.perform(post("/api/apply").session(editor).param("_csrf", token)
                        .param("title", "공고").param("requestKey", key, "b"))
                .andExpect(status().isBadRequest());
        assertEquals(before, store.list("editor", false));
    }

    @Test
    void malformedAndAmbiguousInputNeverChangesTheLedger() throws Exception {
        var editor = login("editor");
        var approver = login("approver");
        String applyToken = csrf(editor);
        String approveToken = csrf(approver);
        String id = Long.toString(store.apply("editor", "주차장 입구 위치 정정").id());
        var before = store.list("approver", true);
        for (String invalid : List.of("", "　 ", "접수\n변경", "가".repeat(81))) {
            mvc.perform(post("/api/apply").session(editor).param("_csrf", applyToken).param("title", invalid))
                    .andExpect(status().isBadRequest());
        }
        mvc.perform(post("/api/apply").session(editor).param("_csrf", applyToken).param("title", "공고", "정정"))
                .andExpect(status().isBadRequest());
        for (String invalid : List.of("0", "-1", "1.5", "9223372036854775808")) {
            mvc.perform(post("/api/approve").session(approver).param("_csrf", approveToken).param("id", invalid))
                    .andExpect(status().isBadRequest());
        }
        mvc.perform(post("/api/approve").session(approver).param("_csrf", approveToken).param("id", id, id))
                .andExpect(status().isBadRequest());
        mvc.perform(post("/api/approve").session(approver).param("_csrf", approveToken)
                        .param("id", Long.toString(Long.MAX_VALUE)))
                .andExpect(status().isConflict());
        assertEquals(before, store.list("approver", true));
    }
}
