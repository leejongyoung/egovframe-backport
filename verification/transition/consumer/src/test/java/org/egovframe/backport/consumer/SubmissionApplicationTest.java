package org.egovframe.backport.consumer;

import org.junit.jupiter.api.Test;
import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.context.ApplicationContext;
import org.springframework.integration.channel.DirectChannel;
import org.springframework.integration.channel.QueueChannel;
import org.springframework.messaging.support.MessageBuilder;
import org.springframework.security.access.AccessDeniedException;
import org.springframework.security.authentication.UsernamePasswordAuthenticationToken;
import org.springframework.security.authorization.AuthorityAuthorizationManager;
import org.springframework.security.core.authority.AuthorityUtils;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNotNull;
import static org.junit.jupiter.api.Assertions.assertNull;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;

class SubmissionApplicationTest {
    private record Versions(String boot, String framework, String security, String integration) {}

    @Test
    void loadedModulesMatchTheSelectedBootBom() {
        Versions expected = switch (System.getProperty("boot.version")) {
            case "4.1.3" -> new Versions("4.1.3", "7.0.11", "7.1.3", "7.1.3");
            case "4.1.4" -> new Versions("4.1.4", "7.0.12", "7.1.4", "7.1.4");
            default -> throw new AssertionError("비교 대상이 아닌 Boot 버전");
        };
        var loaded = new Versions(version(SpringApplication.class), version(ApplicationContext.class),
                version(AuthorityAuthorizationManager.class), version(DirectChannel.class));
        System.out.println(loaded);
        assertEquals(expected, loaded);
        assertEquals(expected.boot(), version(SpringBootApplication.class));
        assertEquals(expected.framework(), version(MessageBuilder.class));
    }

    private static String version(Class<?> type) {
        return type.getPackage().getImplementationVersion();
    }

    @Test
    void onlyWriterReceivesOneReceiptFromTheConfiguredOffice() {
        try (var context = SpringApplication.run(SubmissionApplication.class, "--submission.office=민원실")) {
            var desk = context.getBean(SubmissionApplication.SubmissionDesk.class);
            var receipts = context.getBean("receipts", QueueChannel.class);
            var reader = UsernamePasswordAuthenticationToken.authenticated("reader", null,
                    AuthorityUtils.createAuthorityList("ROLE_READER"));
            var writer = UsernamePasswordAuthenticationToken.authenticated("writer", null,
                    AuthorityUtils.createAuthorityList("ROLE_WRITER"));

            assertThrows(AccessDeniedException.class, () -> desk.submit(reader, "초안"));
            assertNull(receipts.receive(0));
            assertTrue(desk.submit(writer, "변경 신청서"));
            var receipt = receipts.receive(0);
            assertNotNull(receipt);
            assertEquals("민원실 접수: 변경 신청서", receipt.getPayload());
            assertEquals("writer", receipt.getHeaders().get("author"));
            assertNull(receipts.receive(0));
        }
    }
}
