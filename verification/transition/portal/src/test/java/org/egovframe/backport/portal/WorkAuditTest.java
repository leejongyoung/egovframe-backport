package org.egovframe.backport.portal;

import java.time.LocalDateTime;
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
import org.springframework.mock.web.MockMultipartFile;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.web.servlet.setup.MockMvcBuilders;
import org.springframework.transaction.PlatformTransactionManager;
import org.springframework.transaction.support.TransactionTemplate;
import org.springframework.web.context.WebApplicationContext;

import static java.nio.charset.StandardCharsets.UTF_8;
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.multipart;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.redirectedUrl;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@TestInstance(TestInstance.Lifecycle.PER_CLASS)
class WorkAuditTest {
    private static final String AUDIT = "/api/requests/{id}/audit";
    private final String password = UUID.randomUUID().toString();
    private final ConfigurableApplicationContext context = new SpringApplicationBuilder(PortalApplication.class)
            .properties(StarterBindings.defaults()).run("--server.port=0", "--portal.demoPassword=" + password);
    private final MockMvc mvc = MockMvcBuilders.webAppContextSetup((WebApplicationContext) context)
            .addFilters(context.getBean("springSecurityFilterChain", Filter.class)).build();
    private final WorkStore store = context.getBean(WorkStore.class);
    private final JdbcTemplate jdbc = context.getBean(JdbcTemplate.class);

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

    private List<Map<String, String>> timeline(MockHttpSession session, long id) throws Exception {
        var response = mvc.perform(get(AUDIT, id).session(session)).andExpect(status().isOk())
                .andReturn().getResponse();
        return JsonPath.read(response.getContentAsString(UTF_8), "$");
    }

    @Test
    void ownerAndApproverSeeOnlyCommittedEventsInAppendOrder() throws Exception {
        var editor = login("editor");
        var approver = login("approver");
        long id = store.apply("editor", "행사장 배치도 게시").id();
        var file = new MockMultipartFile("file", "배치도.txt", "text/plain", "동문".getBytes(UTF_8));
        mvc.perform(multipart("/api/requests/{id}/attachment", id).file(file)
                        .session(editor).param("_csrf", csrf(editor)))
                .andExpect(status().is2xxSuccessful());
        var pending = timeline(editor, id);
        assertEquals(List.of("APPLY", "ATTACH"), pending.stream().map(e -> e.get("action")).toList());
        new TransactionTemplate(context.getBean(PlatformTransactionManager.class)).executeWithoutResult(status -> {
            store.approve(id, "approver");
            status.setRollbackOnly();
        });
        assertEquals(pending, timeline(approver, id));
        store.approve(id, "approver");
        assertThrows(IllegalStateException.class, () -> store.approve(id, "approver"));
        mvc.perform(post(AUDIT, id).session(approver).param("_csrf", csrf(approver)).param("action", "APPLY"))
                .andExpect(status().isMethodNotAllowed());
        var history = timeline(editor, id);
        assertEquals(pending, history.subList(0, 2));
        assertEquals(List.of("APPLY", "ATTACH", "APPROVE"), history.stream().map(e -> e.get("action")).toList());
        assertEquals(List.of("editor", "editor", "approver"), history.stream().map(e -> e.get("actor")).toList());
        history.forEach(e -> LocalDateTime.parse(e.get("createdAt")));
        assertEquals(history, timeline(approver, id));
    }

    @Test
    void foreignAndRevokedEditorsCannotReadHistory() throws Exception {
        var editor = login("editor");
        long id = store.apply("branch", "분관 운영 시간 정정").id();
        mvc.perform(get(AUDIT, id)).andExpect(status().is3xxRedirection());
        mvc.perform(get(AUDIT, id).session(editor).param("approver", "true")).andExpect(status().isForbidden());
        assertEquals("branch", timeline(login("approver"), id).get(0).get("actor"));
        long own = store.apply("editor", "자료실 이용 안내").id();
        jdbc.update("update authorities set authority = 'ROLE_APPROVER' where user_id = 'editor'");
        try {
            mvc.perform(get(AUDIT, own).session(editor)).andExpect(status().isForbidden());
        } finally {
            jdbc.update("update authorities set authority = 'ROLE_EDITOR' where user_id = 'editor'");
        }
    }

    @Test
    void legacyRequestPreservesAppendOrderAcrossClockChanges() throws Exception {
        var approver = login("approver");
        jdbc.update("insert into work_request (applicant, title) values ('legacy', '이행 전 신청')");
        long id = store.list("legacy", false).get(0).id();
        assertEquals(List.of(), timeline(approver, id));
        jdbc.update("""
                insert into work_audit (request_id, actor, action, created_at) values
                    (?, 'legacy', 'APPLY', '2026-10-25 02:59:00'),
                    (?, 'legacy', 'ATTACH', '2026-10-25 02:01:00'),
                    (?, 'approver', 'APPROVE', '2026-10-25 02:01:00')
                """, id, id, id);
        assertEquals(List.of("APPLY", "ATTACH", "APPROVE"),
                timeline(approver, id).stream().map(e -> e.get("action")).toList());
        mvc.perform(get(AUDIT, Long.MAX_VALUE).session(approver)).andExpect(status().isNotFound());
        mvc.perform(get(AUDIT, 0).session(approver)).andExpect(status().isBadRequest());
    }
}
