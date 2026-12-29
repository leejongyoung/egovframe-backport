package org.egovframe.backport.consumer;

import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;
import java.util.List;

import org.springframework.boot.SpringApplication;
import org.springframework.context.ApplicationContext;
import org.springframework.integration.channel.DirectChannel;
import org.springframework.integration.channel.QueueChannel;
import org.springframework.security.access.AccessDeniedException;
import org.springframework.security.authentication.UsernamePasswordAuthenticationToken;
import org.springframework.security.authorization.AuthorityAuthorizationManager;
import org.springframework.security.core.authority.AuthorityUtils;

/** 재기동할 때마다 기존 접수 내역을 읽고 실제 발급된 접수증 한 건을 기록한다. */
public final class ReceiptLedger {
    public static void main(String[] args) throws IOException {
        var ledger = Path.of("receipts.tsv");
        List<String> history = Files.readAllLines(ledger);
        try (var context = SpringApplication.run(SubmissionApplication.class,
                "--spring.config.location=file:./office.properties")) {
            var desk = context.getBean(SubmissionApplication.SubmissionDesk.class);
            var receipts = context.getBean("receipts", QueueChannel.class);
            var reader = UsernamePasswordAuthenticationToken.authenticated("reader", null,
                    AuthorityUtils.createAuthorityList("ROLE_READER"));
            var writer = UsernamePasswordAuthenticationToken.authenticated("writer", null,
                    AuthorityUtils.createAuthorityList("ROLE_WRITER"));
            try {
                desk.submit(reader, "초안");
                throw new AssertionError("읽기 권한으로 접수 허용");
            } catch (AccessDeniedException expected) {
                if (receipts.receive(0) != null) {
                    throw new AssertionError("거부한 접수에 영수증 발급");
                }
            }
            if (!desk.submit(writer, "변경 신청서")) {
                throw new AssertionError("쓰기 권한으로 접수 실패");
            }
            var receipt = receipts.receive(0);
            if (receipt == null || receipts.receive(0) != null) {
                throw new AssertionError("접수증 누락 또는 중복 발급");
            }
            var entry = (history.size() + 1) + "\t" + receipt.getHeaders().get("author")
                    + "\t" + receipt.getPayload() + "\n";
            Files.writeString(ledger, entry, StandardOpenOption.APPEND);
            String versions = String.join("\t", version(SpringApplication.class), version(ApplicationContext.class),
                    version(AuthorityAuthorizationManager.class), version(DirectChannel.class));
            Files.writeString(Path.of(args[0]), versions + "\n" + String.join("\n", history),
                    StandardOpenOption.CREATE_NEW);
        }
    }

    private static String version(Class<?> type) {
        return type.getPackage().getImplementationVersion();
    }
}
