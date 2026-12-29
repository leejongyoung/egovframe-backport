package org.egovframe.backport.portal;

import java.util.List;

import org.egovframe.backport.portal.WorkStore.Item;
import org.junit.jupiter.api.AfterAll;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.TestInstance;
import org.springframework.boot.builder.SpringApplicationBuilder;
import org.springframework.context.ConfigurableApplicationContext;
import org.springframework.transaction.PlatformTransactionManager;
import org.springframework.transaction.TransactionDefinition;
import org.springframework.transaction.UnexpectedRollbackException;
import org.springframework.transaction.support.TransactionTemplate;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertNotEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;

@TestInstance(TestInstance.Lifecycle.PER_CLASS)
class WorkStoreTest {
    private final ConfigurableApplicationContext context = new SpringApplicationBuilder(PortalApplication.class)
            .properties(StarterBindings.defaults()).run("--server.port=0");
    private final WorkStore store = context.getBean(WorkStore.class);
    private final PlatformTransactionManager manager = context.getBean(PlatformTransactionManager.class);

    @AfterAll
    void close() {
        context.close();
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
    void caughtRepeatApprovalStillRollsBackTheEntireTransaction() {
        Item original = store.apply("park", "산책로 정비 일정 게시");
        assertThrows(UnexpectedRollbackException.class, () -> new TransactionTemplate(manager)
                .executeWithoutResult(status -> {
                    store.apply("park", "우회 경로 추가");
                    store.approve(original.id(), "approver");
                    assertThrows(IllegalStateException.class, () -> store.approve(original.id(), "approver"));
                }));
        assertEquals(List.of(original), store.list("park", false));
        assertEquals("APPROVED", store.approve(original.id(), "approver").status());
    }
}
