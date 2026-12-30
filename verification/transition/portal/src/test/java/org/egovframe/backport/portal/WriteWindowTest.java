package org.egovframe.backport.portal;

import java.util.List;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.BeanCreationException;
import org.springframework.boot.builder.SpringApplicationBuilder;
import org.springframework.context.annotation.AnnotationConfigApplicationContext;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.mock.env.MockEnvironment;
import org.springframework.scheduling.annotation.ScheduledAnnotationBeanPostProcessor;
import org.springframework.scheduling.config.CronTask;
import org.springframework.transaction.PlatformTransactionManager;
import org.springframework.transaction.support.TransactionTemplate;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;

class WriteWindowTest {
    @Test
    void onlyANewDeploymentCanReopenWrites() {
        var environment = new MockEnvironment();
        assertFalse(new WriteWindow(environment).paused());
        environment.setProperty("portal.paused", "true");
        var paused = new WriteWindow(environment);
        environment.setProperty("portal.paused", "false");
        assertThrows(IllegalStateException.class, paused::requireOpen);
        assertFalse(new WriteWindow(environment).paused());
    }

    @Test
    void invalidSettingAbortsStartupInsteadOfOpeningWrites() {
        for (String invalid : new String[] {"", "ture", "0"}) {
            try (var context = new AnnotationConfigApplicationContext()) {
                context.setEnvironment(new MockEnvironment().withProperty("portal.paused", invalid));
                context.register(WriteWindow.class);
                var failure = assertThrows(BeanCreationException.class, context::refresh);
                assertTrue(failure.getMostSpecificCause().getMessage().contains("portal.paused"));
            }
        }
    }

    @Test
    void pausedServicesKeepRequestsReadableAndSkipTheRegisteredJob() {
        String cron = "0 17 3 * * *";
        try (var context = new SpringApplicationBuilder(PortalApplication.class)
                .properties(StarterBindings.defaults()).run("--server.port=0", "--portal.paused=true",
                        "--portal.summary.cron=" + cron)) {
            var store = context.getBean(WorkStore.class);
            var summary = context.getBean(WorkSummary.class);
            var jdbc = context.getBean(JdbcTemplate.class);
            var window = context.getBean(WriteWindow.class);
            var pending = context.getBean(PendingQueue.class);
            var before = store.list("approver", true);
            long id = before.stream().filter(item -> item.status().equals("PENDING") && item.owner().equals("editor"))
                    .findFirst().orElseThrow().id();
            assertThrows(IllegalStateException.class, () -> store.apply("editor", "새 신청"));
            assertThrows(IllegalStateException.class, () -> store.apply("editor", "새 신청", "retry-key"));
            assertThrows(IllegalStateException.class, () -> WorkAudit.record(jdbc, window, id, "editor", "APPLY"));
            var transactions = new TransactionTemplate(context.getBean(PlatformTransactionManager.class));
            transactions.executeWithoutResult(status -> {
                assertThrows(IllegalStateException.class, () -> store.approve(id, "approver"));
                // 롤백 전에도 UPDATE가 보이면 안 된다. 감사 기록 단계에서만 막으면 이미 늦다.
                assertEquals(before, store.list("approver", true));
                assertTrue(status.isRollbackOnly());
                status.setRollbackOnly();
            });
            assertThrows(IllegalStateException.class, summary::refresh);
            context.getBean(ScheduledAnnotationBeanPostProcessor.class).getScheduledTasks().stream()
                    .map(task -> task.getTask()).filter(task -> task instanceof CronTask t && cron.equals(t.getExpression()))
                    .findFirst().orElseThrow().getRunnable().run();
            assertEquals(before, store.list("approver", true));
            assertTrue(store.list("editor", false, before.size()).stream().anyMatch(item -> item.id() == id));
            assertEquals(0, jdbc.queryForObject("select count(*) from work_audit", Integer.class));
            assertEquals(0, jdbc.queryForObject("select count(*) from work_summary", Integer.class));
            // 거부만 하는 게 아니라 기록도 남는다. 재기동 뒤 재적용의 근거다.
            assertEquals(4, jdbc.queryForObject("select count(*) from pending_request", Integer.class));
            assertEquals(List.of("APPLY", "APPLY", "APPROVE", "SUMMARY"),
                    pending.pending().stream().map(PendingQueue.Request::action).toList());
        }
    }
}
