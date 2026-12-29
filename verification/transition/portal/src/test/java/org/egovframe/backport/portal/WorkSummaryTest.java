package org.egovframe.backport.portal;

import java.time.Clock;
import java.time.Instant;
import java.time.ZoneId;
import java.util.List;
import java.util.UUID;

import com.jayway.jsonpath.JsonPath;
import jakarta.servlet.Filter;
import org.egovframe.backport.portal.WorkSummary.Report;
import org.junit.jupiter.api.AfterAll;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.TestInstance;
import org.springframework.boot.builder.SpringApplicationBuilder;
import org.springframework.context.ConfigurableApplicationContext;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Primary;
import org.springframework.dao.DataIntegrityViolationException;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.mock.web.MockHttpSession;
import org.springframework.scheduling.annotation.ScheduledAnnotationBeanPostProcessor;
import org.springframework.scheduling.concurrent.ThreadPoolTaskScheduler;
import org.springframework.scheduling.config.CronTask;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.web.servlet.setup.MockMvcBuilders;
import org.springframework.web.context.WebApplicationContext;

import static java.nio.charset.StandardCharsets.UTF_8;
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.forwardedUrl;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.redirectedUrl;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@TestInstance(TestInstance.Lifecycle.PER_CLASS)
class WorkSummaryTest {
    private static final String CRON = "0 17 3 * * *";
    private static final String DAY = "2026-12-29";

    static class FixedTime {
        @Bean
        @Primary
        Clock fixedClock() {
            return Clock.fixed(Instant.parse("2026-12-28T15:00:00Z"), ZoneId.of("Asia/Seoul"));
        }

        @Bean
        ThreadPoolTaskScheduler taskScheduler(Clock clock) {
            var scheduler = new ThreadPoolTaskScheduler();
            scheduler.setClock(clock);
            return scheduler;
        }
    }

    private final String password = UUID.randomUUID().toString();
    private final ConfigurableApplicationContext context = new SpringApplicationBuilder(PortalApplication.class, FixedTime.class)
            .properties(StarterBindings.defaults()).run("--server.port=0", "--portal.demoPassword=" + password,
                    "--portal.summary.cron=" + CRON);
    private final MockMvc mvc = MockMvcBuilders.webAppContextSetup((WebApplicationContext) context)
            .addFilters(context.getBean("springSecurityFilterChain", Filter.class)).build();
    private final WorkStore store = context.getBean(WorkStore.class);
    private final JdbcTemplate jdbc = context.getBean(JdbcTemplate.class);

    @BeforeEach
    void clear() {
        jdbc.update("delete from work_summary");
        jdbc.update("delete from work_audit");
        jdbc.update("delete from work_request");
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

    private List<Report> reports() {
        return jdbc.query("select report_day, pending_count, approved_count from work_summary order by report_day",
                (row, index) -> new Report(row.getString(1), row.getLong(2), row.getLong(3)));
    }

    @Test
    void scheduledAndApproverRunsRefreshOneSnapshotWithoutChangingYesterday() throws Exception {
        jdbc.update("insert into work_summary (report_day, pending_count, approved_count) values ('2026-12-28', 9, 5)");
        var yesterday = new Report("2026-12-28", 9, 5);
        // 시계를 기다리지 않고 스프링이 이 주기로 등록한 실제 작업을 실행한다.
        var scheduled = context.getBean(ScheduledAnnotationBeanPostProcessor.class).getScheduledTasks().stream()
                .map(task -> task.getTask()).filter(task -> task instanceof CronTask cron && CRON.equals(cron.getExpression()))
                .findFirst().orElseThrow().getRunnable();
        scheduled.run();
        assertEquals(List.of(yesterday, new Report(DAY, 0, 0)), reports());
        long first = store.apply("editor", "청사 안내").id();
        store.apply("branch", "분관 안내");
        scheduled.run();
        scheduled.run();
        assertEquals(List.of(yesterday, new Report(DAY, 2, 0)), reports());
        store.approve(first, "approver");
        var approver = login("approver");
        mvc.perform(post("/api/summary").session(approver).param("_csrf", csrf(approver)))
                .andExpect(status().isOk()).andExpect(jsonPath("$.day").value(DAY))
                .andExpect(jsonPath("$.pending").value(1)).andExpect(jsonPath("$.approved").value(1));
        assertEquals(List.of(yesterday, new Report(DAY, 1, 1)), reports());
    }

    @Test
    void failedRefreshPreservesLastCommittedCounts() {
        var summary = context.getBean(WorkSummary.class);
        long id = store.apply("editor", "신규 안내").id();
        assertEquals(new Report(DAY, 1, 0), summary.refresh());
        store.approve(id, "approver");
        jdbc.execute("alter table work_summary add constraint reject_approval check (approved_count = 0)");
        try {
            assertThrows(DataIntegrityViolationException.class, summary::refresh);
            assertEquals(List.of(new Report(DAY, 1, 0)), reports());
        } finally {
            jdbc.execute("alter table work_summary drop constraint reject_approval");
        }
        assertEquals(new Report(DAY, 0, 1), summary.refresh());
    }

    @Test
    void missingCsrfEditorAndRevokedApproverCannotRunBatch() throws Exception {
        var approver = login("approver");
        mvc.perform(post("/api/summary").session(approver)).andExpect(forwardedUrl("/csrfAccessDenied"));
        var editor = login("editor");
        mvc.perform(post("/api/summary").session(editor).param("_csrf", csrf(editor)))
                .andExpect(status().isForbidden());
        jdbc.update("update authorities set authority = 'ROLE_EDITOR' where user_id = 'approver'");
        try {
            mvc.perform(post("/api/summary").session(approver).param("_csrf", csrf(approver)))
                    .andExpect(status().isForbidden());
            assertEquals(List.of(), reports());
        } finally {
            jdbc.update("update authorities set authority = 'ROLE_APPROVER' where user_id = 'approver'");
        }
    }
}
