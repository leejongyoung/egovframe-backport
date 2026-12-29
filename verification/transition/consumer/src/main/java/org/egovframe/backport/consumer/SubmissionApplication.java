package org.egovframe.backport.consumer;

import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.context.annotation.Bean;
import org.springframework.integration.channel.DirectChannel;
import org.springframework.integration.channel.QueueChannel;
import org.springframework.integration.dsl.IntegrationFlow;
import org.springframework.messaging.support.MessageBuilder;
import org.springframework.security.authorization.AuthorityAuthorizationManager;
import org.springframework.security.core.Authentication;

@SpringBootApplication(proxyBeanMethods = false)
public class SubmissionApplication {
    public static void main(String[] args) {
        SpringApplication.run(SubmissionApplication.class, args);
    }

    interface SubmissionDesk {
        boolean submit(Authentication author, String title);
    }

    @Bean
    DirectChannel submissions() {
        return new DirectChannel();
    }

    @Bean
    QueueChannel receipts() {
        return new QueueChannel();
    }

    @Bean
    SubmissionDesk desk(@Qualifier("submissions") DirectChannel submissions) {
        AuthorityAuthorizationManager<String> write = AuthorityAuthorizationManager.hasRole("WRITER");
        return (author, title) -> {
            write.verify(() -> author, title);
            return submissions.send(MessageBuilder.withPayload(title)
                    .setHeader("author", author.getName()).build());
        };
    }

    @Bean
    IntegrationFlow issueReceipt(@Qualifier("submissions") DirectChannel submissions,
                                 @Qualifier("receipts") QueueChannel receipts,
                                 @Value("${submission.office}") String office) {
        return IntegrationFlow.from(submissions)
                .transform(String.class, title -> office + " 접수: " + title)
                .channel(receipts)
                .get();
    }
}
