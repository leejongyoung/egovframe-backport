package org.egovframe.backport.portal;

import java.util.List;
import java.util.UUID;

import javax.sql.DataSource;

import org.junit.jupiter.api.Test;
import org.springframework.boot.builder.SpringApplicationBuilder;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.security.authentication.UsernamePasswordAuthenticationToken;
import org.springframework.security.core.authority.SimpleGrantedAuthority;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;

/** 전환 중 기록한 쓰기를 재기동 뒤 기록 순서대로 다시 적용한다. */
class PendingReplayTest {
    @Test
    void recordsOfPausedWritesAreReplayedInOrderAfterResume() throws Exception {
        // 전환 전 정상 기동 → 전환 중 기동 → 재기동 기동이 한 H2 메모리 DB를 공유한다.
        String password = UUID.randomUUID().toString();
        String url = "jdbc:h2:mem:replay-" + UUID.randomUUID() + ";DB_CLOSE_DELAY=-1";
        var props = new java.util.HashMap<String, Object>();
        props.put("portal.jdbcUrl", url);
        props.put("portal.user", "sa");
        props.put("portal.password", password);
        props.put("portal.demoPassword", password);
        // 전환 중 기동: 쓰기 중지로 띄워 같은 DB의 쓰기만 막는다. 재기동 기동은 쓰기 재개로 띄운다.
        try (var prepared = new SpringApplicationBuilder(PortalApplication.class)
                .properties(StarterBindings.defaults()).properties(props).run("--server.port=0");
             var paused = new SpringApplicationBuilder(PortalApplication.class)
                     .properties(StarterBindings.defaults()).properties(props)
                     .run("--server.port=0", "--portal.paused=true");
             var resumed = new SpringApplicationBuilder(PortalApplication.class)
                     .properties(StarterBindings.defaults()).properties(props).run("--server.port=0")) {
            var pausedStore = paused.getBean(WorkStore.class);
            var pausedQueue = paused.getBean(PendingQueue.class);
            var pausedJdbc = paused.getBean(JdbcTemplate.class);
            var before = pausedStore.list("approver", true);
            long id = before.stream().filter(item -> item.status().equals("PENDING")
                    && item.owner().equals("editor")).findFirst().orElseThrow().id();

            // 전환 중 요청은 거부되면서 대기 목록에 기록된다.
            assertThrows(IllegalStateException.class, () -> pausedStore.apply("editor", "전환 중 신청"));
            assertThrows(IllegalStateException.class, () -> pausedStore.approve(id, "approver"));
            assertEquals(List.of("APPLY", "APPROVE"),
                    pausedQueue.pending().stream().map(PendingQueue.Request::action).toList());
            assertEquals(before, pausedStore.list("approver", true));

            // 재기동: 같은 DB에서 쓰기 재개 기동 후 재적용을 실행한다.
            var resumedJdbc = resumed.getBean(JdbcTemplate.class);
            var resumedStore = resumed.getBean(WorkStore.class);
            var resumedQueue = resumed.getBean(PendingQueue.class);
            var replay = resumed.getBean(PendingReplay.class);
            var actor = UsernamePasswordAuthenticationToken.authenticated("approver", null,
                    List.of(new SimpleGrantedAuthority("ROLE_APPROVER")));
            assertEquals(2, replay.run(actor));

            // 기록 순서대로 재적용됐다: 전환 중 신청이 새로 만들어지고, 전환 중 승인하던 기존 요청이 승인된다.
            var after = resumedStore.list("approver", true);
            assertEquals(6, after.size());
            var replayed = after.stream().filter(item -> item.title().equals("전환 중 신청")).findFirst().orElseThrow();
            assertEquals("PENDING", replayed.status());
            assertEquals("editor", replayed.owner());
            var approved = after.stream().filter(item -> item.id() == id).findFirst().orElseThrow();
            assertEquals("APPROVED", approved.status());
            assertEquals("editor", approved.owner());
            assertEquals("approver", resumedJdbc.queryForObject(
                    "select approved_by from work_request where id = ?", String.class, id));
            assertTrue(resumedQueue.pending().isEmpty());
            assertEquals(2, resumedJdbc.queryForObject("select count(*) from work_audit", Integer.class));
        }
    }
}
