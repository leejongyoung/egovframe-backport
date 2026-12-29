package org.egovframe.backport.portal;

import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.CyclicBarrier;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;
import java.util.function.Consumer;

import org.egovframe.backport.portal.WorkStore.Item;
import org.junit.jupiter.api.AfterAll;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.TestInstance;
import org.springframework.boot.builder.SpringApplicationBuilder;
import org.springframework.context.ConfigurableApplicationContext;
import org.springframework.dao.DuplicateKeyException;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.transaction.PlatformTransactionManager;
import org.springframework.transaction.TransactionDefinition;
import org.springframework.transaction.UnexpectedRollbackException;
import org.springframework.transaction.support.TransactionTemplate;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertInstanceOf;
import static org.junit.jupiter.api.Assertions.assertNotEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;

@TestInstance(TestInstance.Lifecycle.PER_CLASS)
class WorkStoreTest {
    private final ConfigurableApplicationContext context = new SpringApplicationBuilder(PortalApplication.class)
            .properties(StarterBindings.defaults()).run("--server.port=0");
    private final WorkStore store = context.getBean(WorkStore.class);
    private final JdbcTemplate jdbc = context.getBean(JdbcTemplate.class);
    private final PlatformTransactionManager manager = context.getBean(PlatformTransactionManager.class);

    @AfterAll
    void close() {
        context.close();
    }

    private List<List<String>> history(long id) {
        return jdbc.query("select actor, action from work_audit where request_id = ? order by id",
                (row, index) -> List.of(row.getString("actor"), row.getString("action")), id);
    }

    // 서로 다른 스레드에서 트랜잭션 프록시를 동시에 호출하고, 패자의 예외까지 확인한다.
    private String singleWinner(String first, String second, Class<? extends RuntimeException> conflict,
                                Consumer<String> attempt) throws Exception {
        var start = new CyclicBarrier(2);
        var pool = Executors.newFixedThreadPool(2);
        try {
            var results = new ArrayList<Future<String>>();
            for (String input : List.of(first, second)) {
                results.add(pool.submit(() -> {
                    start.await(5, TimeUnit.SECONDS);
                    attempt.accept(input);
                    return input;
                }));
            }
            var winners = new ArrayList<String>();
            for (var result : results) {
                try {
                    winners.add(result.get(5, TimeUnit.SECONDS));
                } catch (ExecutionException failure) {
                    assertInstanceOf(conflict, failure.getCause());
                }
            }
            assertEquals(1, winners.size());
            return winners.get(0);
        } finally {
            pool.shutdownNow();
        }
    }

    @Test
    void sameTitleDoesNotMergeApplicationsOrExposeOtherApplicants() {
        String title = "도서관 '휴관일' 안내 수정";
        Item first = store.apply("library", title);
        Item other = store.apply("branch", title);
        Item last = store.apply("library", title);
        assertEquals(new Item(first.id(), title, "library", "PENDING"), first);
        assertNotEquals(first.id(), last.id());
        assertEquals(List.of(last, first), store.list("library", false));
        assertEquals(List.of(other), store.list("branch", false));
        assertTrue(store.list("approver", false).isEmpty());
        var all = store.list("approver", true);
        assertEquals(List.of(last, other, first), all.subList(0, 3));
        assertEquals(List.of(last, other), store.list("approver", true, 2));
        assertEquals(List.of(last), store.list("library", false, 1));
        assertEquals(List.of(other), store.list("branch", false, 1));
    }

    @Test
    void concurrentReplayAcceptsOnlyOneTitleAndScopesTheKeyToItsApplicant() throws Exception {
        String key = "notice-1";
        String winner = singleWinner("개관 안내", "휴관 안내", DuplicateKeyException.class,
                title -> store.apply("museum", title, key));
        var mine = store.list("museum", false);
        assertEquals(1, mine.size());
        Item saved = mine.get(0);
        assertEquals(winner, saved.title());
        assertEquals(List.of(List.of("museum", "APPLY")), history(saved.id()));
        Item next = store.apply("museum", winner, "notice-2");
        Item other = store.apply("gallery", winner, key);
        assertEquals(List.of(next, saved), store.list("museum", false));
        assertEquals(List.of(other), store.list("gallery", false));
    }

    @Test
    void concurrentApproversCannotOverwriteTheWinnerOrAddAnExtraAuditEntry() throws Exception {
        Item pending = store.apply("school", "체육관 개방 안내");
        Item approved = new Item(pending.id(), pending.title(), pending.owner(), "APPROVED");
        String winner = singleWinner("north", "south", IllegalStateException.class,
                actor -> assertEquals(approved, store.approve(pending.id(), actor)));
        assertEquals(List.of(approved), store.list("school", false));
        assertEquals(winner, jdbc.queryForObject("select approved_by from work_request where id = ?",
                String.class, pending.id()));
        assertEquals(List.of(List.of("school", "APPLY"), List.of(winner, "APPROVE")), history(pending.id()));
    }

    @Test
    void onlyPendingRequestsCanBeApprovedAndTheOwnerSeesTheDecision() {
        Item pending = store.apply("center", "강좌 모집 기간 연장");
        Item approved = store.approve(pending.id(), "approver");
        assertEquals(new Item(pending.id(), pending.title(), pending.owner(), "APPROVED"), approved);
        assertThrows(IllegalStateException.class, () -> store.approve(pending.id(), "approver"));
        assertThrows(IllegalStateException.class, () -> store.approve(-1, "approver"));
        assertEquals(List.of(approved), store.list("center", false));
        assertTrue(store.list("approver", true).contains(approved));
    }

    @Test
    void uncommittedApplicationIsPrivateUntilCommit() {
        var reader = new TransactionTemplate(manager);
        reader.setPropagationBehavior(TransactionDefinition.PROPAGATION_REQUIRES_NEW);
        Item submitted = new TransactionTemplate(manager).execute(status -> {
            Item item = store.apply("office", "청사 출입구 안내 변경");
            assertEquals(List.of(item), store.list("office", false));
            reader.executeWithoutResult(inner -> assertFalse(store.list("approver", true).contains(item)));
            return item;
        });
        assertTrue(store.list("approver", true).contains(submitted));
    }

    @Test
    void duplicateKeyRollsBackTheBatchAndReleasesItsNewKeys() {
        Item original = store.apply("hall", "대관 공고", "hall-1");
        assertThrows(DuplicateKeyException.class, () -> new TransactionTemplate(manager)
                .executeWithoutResult(status -> {
                    store.apply("hall", "신청 기간 연장", "hall-2");
                    store.approve(original.id(), "approver");
                    store.apply("hall", "대관 공고", "hall-1");
                }));
        assertEquals(List.of(original), store.list("hall", false));
        assertEquals(List.of(List.of("hall", "APPLY")), history(original.id()));
        Item retry = store.apply("hall", "신청 기간 연장", "hall-2");
        assertEquals(List.of(retry, original), store.list("hall", false));
    }

    @Test
    void caughtRepeatApprovalStillRollsBackTheEntireTransaction() {
        Item original = store.apply("park", "산책로 정비 일정 게시");
        assertThrows(UnexpectedRollbackException.class, () -> new TransactionTemplate(manager)
                .executeWithoutResult(status -> {
                    store.apply("park", "우회 경로 추가");
                    store.approve(original.id(), "approver");
                    assertThrows(IllegalStateException.class, () -> store.approve(original.id(), "approver"));
                }));
        assertEquals(List.of(original), store.list("park", false));
        assertEquals(List.of(List.of("park", "APPLY")), history(original.id()));
        assertEquals("APPROVED", store.approve(original.id(), "approver").status());
    }
}
