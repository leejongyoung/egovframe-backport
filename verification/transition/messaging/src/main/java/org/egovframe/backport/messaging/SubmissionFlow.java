package org.egovframe.backport.messaging;

import java.nio.ByteBuffer;
import java.nio.charset.CharacterCodingException;
import java.nio.charset.StandardCharsets;

import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.context.annotation.Bean;
import org.springframework.integration.channel.QueueChannel;
import org.springframework.integration.core.MessageSelector;
import org.springframework.integration.dsl.IntegrationFlow;
import org.springframework.messaging.Message;

@SpringBootApplication(proxyBeanMethods = false)
public class SubmissionFlow {
    public interface Intake {
        void send(Message<byte[]> submission);
    }

    @Bean
    QueueChannel drafts() {
        return new QueueChannel();
    }

    @Bean
    QueueChannel receipts() {
        return new QueueChannel();
    }

    @Bean
    QueueChannel failures() {
        return new QueueChannel();
    }

    @Bean
    IntegrationFlow submissions(@Qualifier("drafts") QueueChannel drafts,
                                @Qualifier("receipts") QueueChannel receipts,
                                @Qualifier("failures") QueueChannel failures) {
        MessageSelector submitted = message -> "submitted".equals(message.getHeaders().get("stage"));
        return IntegrationFlow.from(Intake.class, gateway -> gateway.errorChannel(failures))
                .filter(submitted, filter -> filter.discardChannel(drafts))
                .transform(byte[].class, SubmissionFlow::decode)
                .channel(receipts)
                .get();
    }

    private static String decode(byte[] payload) {
        try {
            return StandardCharsets.UTF_8.newDecoder().decode(ByteBuffer.wrap(payload)).toString();
        }
        catch (CharacterCodingException ex) {
            throw new IllegalArgumentException("신청서 본문이 UTF-8이 아닙니다.", ex);
        }
    }
}
