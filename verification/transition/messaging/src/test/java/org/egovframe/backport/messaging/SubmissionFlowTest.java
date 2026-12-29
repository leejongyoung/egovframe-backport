package org.egovframe.backport.messaging;

import java.nio.charset.MalformedInputException;
import java.nio.charset.StandardCharsets;

import org.junit.jupiter.api.AfterAll;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeAll;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.TestInstance;
import org.springframework.boot.SpringApplication;
import org.springframework.context.ConfigurableApplicationContext;
import org.springframework.dao.DuplicateKeyException;
import org.springframework.integration.channel.QueueChannel;
import org.springframework.integration.transformer.MessageTransformationException;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.messaging.Message;
import org.springframework.messaging.support.ErrorMessage;
import org.springframework.messaging.support.MessageBuilder;
import org.springframework.transaction.support.TransactionTemplate;

import static org.junit.jupiter.api.Assertions.assertArrayEquals;
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertInstanceOf;
import static org.junit.jupiter.api.Assertions.assertNotNull;
import static org.junit.jupiter.api.Assertions.assertNull;
import static org.junit.jupiter.api.Assertions.assertThrows;

/** 공통 IntegrationTest의 순서·정수 헤더·제출 상태별 변환을 Boot 게이트웨이와 오류 채널까지 대조한다. */
@TestInstance(TestInstance.Lifecycle.PER_CLASS)
class SubmissionFlowTest {
    private final ConfigurableApplicationContext context = SpringApplication.run(SubmissionFlow.class);
    private final SubmissionFlow.Intake intake = context.getBean(SubmissionFlow.Intake.class);
    private final QueueChannel drafts = context.getBean("drafts", QueueChannel.class);
    private final QueueChannel receipts = context.getBean("receipts", QueueChannel.class);
    private final QueueChannel failures = context.getBean("failures", QueueChannel.class);
    private final SubmissionJournal journal = context.getBean(SubmissionJournal.class);
    private final JdbcTemplate jdbc = context.getBean(JdbcTemplate.class);
    private final TransactionTemplate transactions = context.getBean(TransactionTemplate.class);

    @BeforeAll
    void createJournal() {
        jdbc.execute("""
                create table submission_log (
                    entry_id integer primary key,
                    stage varchar(32) not null,
                    body varbinary not null
                )
                """);
    }

    @AfterAll
    void close() {
        context.close();
    }

    @AfterEach
    void assertQueuesEmpty() {
        assertNull(drafts.receive(0));
        assertNull(receipts.receive(0));
        assertNull(failures.receive(0));
    }

    @Test
    void submittedBodiesAreDecodedInOrderWithTypedHeaders() {
        intake.send(message("submitted", 1, "신청 완료".getBytes(StandardCharsets.UTF_8)));
        intake.send(message("submitted", 2, "주소 변경".getBytes(StandardCharsets.UTF_8)));

        assertReceipt(1, "신청 완료");
        assertReceipt(2, "주소 변경");
    }

    @Test
    void draftBypassesDecodingEvenWithAnIncompleteUtf8Character() {
        intake.send(message("draft", 3, new byte[] {(byte) 0xED}));

        assertIncompleteDraft(3);
    }

    @Test
    void malformedSubmissionGoesOnlyToFailuresAndNextSubmissionSucceeds() {
        intake.send(message("submitted", 4, new byte[] {(byte) 0xED}));

        assertMalformedSubmission(4);
        assertNull(receipts.receive(0));

        intake.send(message("submitted", 5, "재접수".getBytes(StandardCharsets.UTF_8)));
        assertReceipt(5, "재접수");
    }

    @Test
    void commitRoutesSnapshotsInSubmissionOrderEvenAfterAConversionFailure() {
        byte[] buffer = "신청".getBytes(StandardCharsets.UTF_8);
        transactions.executeWithoutResult(status -> {
            journal.append(9, "submitted", buffer);
            buffer[0] = 0;
            journal.append(8, "draft", new byte[] {(byte) 0xED});
            journal.append(7, "submitted", new byte[] {(byte) 0xED});
            journal.append(6, "submitted", "정정".getBytes(StandardCharsets.UTF_8));
            assertQueuesEmpty();
        });

        assertReceipt(9, "신청");
        assertIncompleteDraft(8);
        assertMalformedSubmission(7);
        assertReceipt(6, "정정");
        assertArrayEquals("신청".getBytes(StandardCharsets.UTF_8), storedBody(9));
        assertArrayEquals(new byte[] {(byte) 0xED}, storedBody(7));
    }

    @Test
    void cancellationDiscardsAllPendingDeliveriesAndAllowsResubmission() {
        transactions.executeWithoutResult(status -> {
            journal.append(10, "submitted", "취소".getBytes(StandardCharsets.UTF_8));
            journal.append(11, "draft", new byte[] {(byte) 0xED});
            journal.append(12, "submitted", new byte[] {(byte) 0xED});
            assertArrayEquals("취소".getBytes(StandardCharsets.UTF_8), storedBody(10));
            status.setRollbackOnly();
        });

        assertQueuesEmpty();
        assertEquals(0, jdbc.queryForObject(
                "select count(*) from submission_log where entry_id between 10 and 12", Integer.class));
        journal.append(10, "submitted", "재신청".getBytes(StandardCharsets.UTF_8));
        assertReceipt(10, "재신청");
        assertArrayEquals("재신청".getBytes(StandardCharsets.UTF_8), storedBody(10));
    }

    @Test
    void duplicateEntryRollsBackEarlierWorkWithoutPublishingItsReceipt() {
        assertThrows(DuplicateKeyException.class, () -> transactions.executeWithoutResult(status -> {
            journal.append(13, "submitted", "첫 기록".getBytes(StandardCharsets.UTF_8));
            journal.append(13, "submitted", "중복".getBytes(StandardCharsets.UTF_8));
        }));

        assertQueuesEmpty();
        journal.append(13, "submitted", "다시 접수".getBytes(StandardCharsets.UTF_8));
        assertReceipt(13, "다시 접수");
    }

    private byte[] storedBody(int position) {
        return jdbc.queryForObject("select body from submission_log where entry_id = ?", byte[].class, position);
    }

    private void assertIncompleteDraft(int position) {
        Message<?> draft = drafts.receive(0);
        assertHeaders(draft, "draft", position);
        assertArrayEquals(new byte[] {(byte) 0xED}, assertInstanceOf(byte[].class, draft.getPayload()));
    }

    private void assertMalformedSubmission(int position) {
        ErrorMessage error = assertInstanceOf(ErrorMessage.class, failures.receive(0));
        var failure = assertInstanceOf(MessageTransformationException.class, error.getPayload());
        assertInstanceOf(MalformedInputException.class, failure.getMostSpecificCause());
        Message<?> failed = failure.getFailedMessage();
        assertHeaders(failed, "submitted", position);
        assertArrayEquals(new byte[] {(byte) 0xED}, assertInstanceOf(byte[].class, failed.getPayload()));
    }

    private static Message<byte[]> message(String stage, int position, byte[] payload) {
        return MessageBuilder.withPayload(payload).setHeader("stage", stage).setHeader("position", position).build();
    }

    private void assertReceipt(int position, String text) {
        Message<?> receipt = receipts.receive(0);
        assertHeaders(receipt, "submitted", position);
        assertEquals(text, receipt.getPayload());
    }

    private static void assertHeaders(Message<?> message, String stage, int position) {
        assertNotNull(message);
        assertEquals(stage, message.getHeaders().get("stage", String.class));
        assertEquals(position, message.getHeaders().get("position", Integer.class));
        assertThrows(IllegalArgumentException.class, () -> message.getHeaders().get("position", String.class));
    }
}
