package org.egovframe.backport.messaging;

import java.nio.charset.MalformedInputException;
import java.nio.charset.StandardCharsets;

import org.junit.jupiter.api.AfterAll;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.TestInstance;
import org.springframework.boot.SpringApplication;
import org.springframework.context.ConfigurableApplicationContext;
import org.springframework.integration.channel.QueueChannel;
import org.springframework.integration.transformer.MessageTransformationException;
import org.springframework.messaging.Message;
import org.springframework.messaging.support.ErrorMessage;
import org.springframework.messaging.support.MessageBuilder;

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

    @AfterAll
    void close() {
        context.close();
    }

    @AfterEach
    void noOtherDeliveries() {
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

        Message<?> draft = drafts.receive(0);
        assertHeaders(draft, "draft", 3);
        assertArrayEquals(new byte[] {(byte) 0xED}, assertInstanceOf(byte[].class, draft.getPayload()));
    }

    @Test
    void malformedSubmissionGoesOnlyToFailuresAndNextSubmissionSucceeds() {
        intake.send(message("submitted", 4, new byte[] {(byte) 0xED}));

        ErrorMessage error = assertInstanceOf(ErrorMessage.class, failures.receive(0));
        var failure = assertInstanceOf(MessageTransformationException.class, error.getPayload());
        assertInstanceOf(MalformedInputException.class, failure.getMostSpecificCause());
        Message<?> failed = failure.getFailedMessage();
        assertHeaders(failed, "submitted", 4);
        assertArrayEquals(new byte[] {(byte) 0xED}, assertInstanceOf(byte[].class, failed.getPayload()));
        assertNull(receipts.receive(0));

        intake.send(message("submitted", 5, "재접수".getBytes(StandardCharsets.UTF_8)));
        assertReceipt(5, "재접수");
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
