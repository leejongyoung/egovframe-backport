package org.egovframe.backport;

import org.junit.Test;
import org.springframework.integration.channel.DirectChannel;
import org.springframework.integration.channel.PublishSubscribeChannel;
import org.springframework.integration.channel.QueueChannel;
import org.springframework.messaging.Message;
import org.springframework.messaging.MessageHandler;
import org.springframework.messaging.support.MessageBuilder;

import static org.junit.Assert.assertEquals;
import static org.junit.Assert.assertFalse;
import static org.junit.Assert.assertNotNull;
import static org.junit.Assert.assertNull;
import static org.junit.Assert.assertThrows;
import static org.junit.Assert.assertTrue;

public class IntegrationTest {
    @Test
    public void integrationAndMessagingMatchSelectedLine() {
        String line = System.getProperty("egov.line");
        String version = System.getProperty("egov.integration", "");
        assertTrue("egov.line=" + line + ", egov.integration=" + version,
                ("4.3.2".equals(line) && version.startsWith("5.5."))
                || ("5.1.0-Beta-2".equals(line) && version.startsWith("6.5.")));
        assertEquals("spring-integration-core", version,
                DirectChannel.class.getPackage().getImplementationVersion());
        assertEquals("spring-messaging", System.getProperty("egov.framework", ""),
                Message.class.getPackage().getImplementationVersion());
    }

    @Test
    public void directDeliveryPreservesOrderAndTypedHeaders() {
        DirectChannel input = new DirectChannel();
        QueueChannel output = new QueueChannel(2);
        input.subscribe(message -> assertTrue(output.send(message, 0)));

        assertTrue(input.send(message("first", 1)));
        assertTrue(input.send(message("second", 2)));

        Message<?> first = output.receive(0);
        assertNotNull(first);
        assertEquals("first", first.getPayload());
        assertEquals(Integer.valueOf(1), first.getHeaders().get("position", Integer.class));
        assertThrows(IllegalArgumentException.class, () -> first.getHeaders().get("position", String.class));
        Message<?> second = output.receive(0);
        assertNotNull(second);
        assertEquals("second", second.getPayload());
        assertEquals(Integer.valueOf(2), second.getHeaders().get("position", Integer.class));
        assertNull(output.receive(0));
    }

    @Test
    public void fullQueueRejectsNewMessageWithoutReplacingPendingDelivery() {
        QueueChannel queue = new QueueChannel(1);
        Message<String> pending = message("pending", 1);
        Message<String> next = message("next", 2);
        assertTrue(queue.send(pending, 0));
        assertFalse(queue.send(next, 0));
        assertEquals(pending, queue.receive(0));
        assertTrue(queue.send(next, 0));
        assertEquals(next, queue.receive(0));
        assertNull(queue.receive(0));
    }

    @Test
    public void unsubscribingStopsOnlyFutureDeliveriesToThatSubscriber() {
        PublishSubscribeChannel updates = new PublishSubscribeChannel();
        QueueChannel archive = new QueueChannel(2);
        QueueChannel preview = new QueueChannel(2);
        MessageHandler previewHandler = event -> assertTrue(preview.send(event, 0));
        updates.subscribe(event -> assertTrue(archive.send(event, 0)));
        updates.subscribe(previewHandler);

        Message<String> draft = message("draft", 1);
        Message<String> submitted = message("submitted", 2);
        assertTrue(updates.send(draft));
        assertTrue(updates.unsubscribe(previewHandler));
        assertTrue(updates.send(submitted));

        assertEquals(draft, preview.receive(0));
        assertNull(preview.receive(0));
        assertEquals(draft, archive.receive(0));
        assertEquals(submitted, archive.receive(0));
        assertNull(archive.receive(0));
    }

    @Test
    public void forwardingChangesOnlyTheOutgoingHeaders() {
        Message<String> original = MessageBuilder.withPayload("draft")
                .setHeader("position", 1).setHeader("stage", "preview").setHeader("note", "internal").build();
        Message<String> forwarded = MessageBuilder.fromMessage(original)
                .setHeaderIfAbsent("position", 2).setHeader("stage", "archive").removeHeader("note").build();

        assertEquals("draft", forwarded.getPayload());
        assertEquals(Integer.valueOf(1), forwarded.getHeaders().get("position", Integer.class));
        assertEquals("archive", forwarded.getHeaders().get("stage"));
        assertFalse(forwarded.getHeaders().containsKey("note"));
        assertEquals("preview", original.getHeaders().get("stage"));
        assertEquals("internal", original.getHeaders().get("note"));
    }

    private static Message<String> message(String payload, int position) {
        return MessageBuilder.withPayload(payload).setHeader("position", position).build();
    }
}
