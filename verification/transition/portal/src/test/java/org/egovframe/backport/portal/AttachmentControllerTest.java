package org.egovframe.backport.portal;

import java.util.List;
import java.util.UUID;

import com.jayway.jsonpath.JsonPath;
import jakarta.servlet.Filter;
import jakarta.servlet.ServletException;
import org.junit.jupiter.api.AfterAll;
import org.junit.jupiter.api.BeforeAll;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.TestInstance;
import org.springframework.boot.builder.SpringApplicationBuilder;
import org.springframework.context.ConfigurableApplicationContext;
import org.springframework.dao.DataIntegrityViolationException;
import org.springframework.http.ContentDisposition;
import org.springframework.http.HttpHeaders;
import org.springframework.http.MediaType;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.mock.web.MockHttpSession;
import org.springframework.mock.web.MockMultipartFile;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.web.servlet.ResultActions;
import org.springframework.test.web.servlet.setup.MockMvcBuilders;
import org.springframework.web.context.WebApplicationContext;

import static java.nio.charset.StandardCharsets.UTF_8;
import static org.junit.jupiter.api.Assertions.assertArrayEquals;
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertInstanceOf;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.multipart;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.forwardedUrl;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.redirectedUrl;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@TestInstance(TestInstance.Lifecycle.PER_CLASS)
class AttachmentControllerTest {
    private static final String PATH = "/api/requests/{id}/attachment";
    private final String password = UUID.randomUUID().toString();
    private final ConfigurableApplicationContext context = new SpringApplicationBuilder(PortalApplication.class)
            .properties(StarterBindings.defaults()).run("--server.port=0", "--portal.demoPassword=" + password);
    private final MockMvc mvc = MockMvcBuilders.webAppContextSetup((WebApplicationContext) context)
            .addFilters(context.getBean("springSecurityFilterChain", Filter.class)).build();
    private final WorkStore store = context.getBean(WorkStore.class);
    private final JdbcTemplate jdbc = context.getBean(JdbcTemplate.class);
    private MockHttpSession editor;
    private MockHttpSession approver;

    @BeforeAll
    void sessions() throws Exception {
        editor = login("editor");
        approver = login("approver");
    }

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

    private ResultActions upload(MockHttpSession session, long id, MockMultipartFile... files) throws Exception {
        var request = multipart(PATH, id);
        for (var file : files) {
            request.file(file);
        }
        return mvc.perform(request.session(session).header("X-CSRF-TOKEN", csrf(session)));
    }

    private List<String> actions(long id) {
        return jdbc.queryForList("select action from work_audit where request_id = ? order by id", String.class, id);
    }

    @Test
    void binaryAtLimitSurvivesApprovalWithoutBeingReplacedOrServedInline() throws Exception {
        long id = store.apply("editor", "자료 원본 확인").id();
        mvc.perform(get(PATH, id).session(editor)).andExpect(status().isNotFound());
        var bytes = new byte[1024 * 1024];
        for (int i = 0; i < bytes.length; ++i) {
            bytes[i] = (byte) i;
        }
        String name = "접수 자료 (1).bin";
        upload(editor, id, new MockMultipartFile("file", name, "text/html", bytes)).andExpect(status().isCreated());
        upload(editor, id, new MockMultipartFile("file", "수정.bin", null, new byte[]{1})).andExpect(status().isConflict());
        store.approve(id, "approver");
        for (var session : List.of(editor, approver)) {
            var response = mvc.perform(get(PATH, id).session(session)).andExpect(status().isOk())
                    .andReturn().getResponse();
            var disposition = ContentDisposition.parse(response.getHeader(HttpHeaders.CONTENT_DISPOSITION));
            assertTrue(disposition.isAttachment());
            assertEquals(name, disposition.getFilename());
            assertEquals(MediaType.APPLICATION_OCTET_STREAM_VALUE, response.getContentType());
            assertEquals("nosniff", response.getHeader("X-Content-Type-Options"));
            assertArrayEquals(bytes, response.getContentAsByteArray());
        }
        assertEquals(List.of("APPLY", "ATTACH", "APPROVE"), actions(id));
    }

    @Test
    void onlyCurrentOwnerCanAttachBeforeApprovalAndOnlyOwnerOrApproverCanRead() throws Exception {
        jdbc.update("insert into users (user_id, password, enabled) select 'branch', password, enabled from users where user_id = 'editor'");
        jdbc.update("insert into authorities (user_id, authority) values ('branch', 'ROLE_EDITOR')");
        var branch = login("branch");
        long id = store.apply("editor", "자료 보완").id();
        var file = new MockMultipartFile("file", "자료.txt", null, "원본".getBytes(UTF_8));
        mvc.perform(multipart(PATH, id).file(file).session(editor)).andExpect(forwardedUrl("/csrfAccessDenied"));
        assertEquals(List.of("APPLY"), actions(id));
        upload(approver, id, file).andExpect(status().isForbidden());
        upload(branch, id, file).andExpect(status().isForbidden());
        upload(editor, id, file).andExpect(status().isCreated());
        mvc.perform(get(PATH, id).session(branch)).andExpect(status().isForbidden());
        long approved = store.apply("editor", "이미 처리한 건").id();
        store.approve(approved, "approver");
        upload(editor, approved, file).andExpect(status().isConflict());
        assertEquals(List.of("APPLY", "APPROVE"), actions(approved));
        jdbc.update("update authorities set authority = 'ROLE_APPROVER' where user_id = 'editor'");
        try {
            mvc.perform(get(PATH, id).session(editor)).andExpect(status().isForbidden());
            upload(editor, id, file).andExpect(status().isForbidden());
        } finally {
            jdbc.update("update authorities set authority = 'ROLE_EDITOR' where user_id = 'editor'");
        }
        assertEquals(List.of("APPLY", "ATTACH"), actions(id));
    }

    @Test
    void rejectsAmbiguousPartsUnsafeNamesAndOversizeBeforeWriting() throws Exception {
        long id = store.apply("editor", "첨부 양식 확인").id();
        byte[] data = {1};
        var file = new MockMultipartFile("file", "자료.txt", null, data);
        upload(editor, id).andExpect(status().isBadRequest());
        upload(editor, id, file, file).andExpect(status().isBadRequest());
        upload(editor, id, file, new MockMultipartFile("extra", "자료.txt", null, data)).andExpect(status().isBadRequest());
        upload(editor, id, new MockMultipartFile("file", "자료.txt", null, new byte[0])).andExpect(status().isBadRequest());
        upload(editor, id, new MockMultipartFile("file", "자료.txt", null, new byte[1024 * 1024 + 1])).andExpect(status().is(413));
        for (String name : List.of("", "..", "../보고서", "C:\\보고서", "자료\r\n.txt", "자료\".txt", "NUL.txt", "가".repeat(151))) {
            upload(editor, id, new MockMultipartFile("file", name, null, data)).andExpect(status().isBadRequest());
        }
        mvc.perform(get(PATH, id).session(approver)).andExpect(status().isNotFound());
        assertEquals(List.of("APPLY"), actions(id));
    }

    @Test
    void auditFailureRollsBackAttachment() throws Exception {
        long id = store.apply("editor", "감사 기록 실패").id();
        jdbc.execute("alter table work_audit add constraint reject_attach check (action <> 'ATTACH' or request_id <> " + id + ")");
        try {
            var file = new MockMultipartFile("file", "자료.txt", null, new byte[]{1});
            var error = assertThrows(ServletException.class, () -> upload(editor, id, file));
            assertInstanceOf(DataIntegrityViolationException.class, error.getCause());
        } finally {
            jdbc.execute("alter table work_audit drop constraint reject_attach");
        }
        mvc.perform(get(PATH, id).session(editor)).andExpect(status().isNotFound());
        assertEquals(List.of("APPLY"), actions(id));
    }
}
