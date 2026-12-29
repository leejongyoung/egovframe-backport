package org.egovframe.backport.jdbc;

import java.net.URISyntaxException;
import java.nio.file.Path;
import java.sql.SQLException;
import java.util.List;
import javax.sql.DataSource;

import org.egovframe.backport.jdbc.AccessLogAutoConfiguration.AccessLog;
import org.junit.jupiter.api.Test;
import org.springframework.boot.SpringApplication;
import org.springframework.boot.SpringBootConfiguration;
import org.springframework.boot.autoconfigure.EnableAutoConfiguration;
import org.springframework.boot.jdbc.autoconfigure.DataSourceAutoConfiguration;
import org.springframework.transaction.support.TransactionTemplate;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNull;
import static org.junit.jupiter.api.Assertions.assertSame;
import static org.junit.jupiter.api.Assertions.assertTrue;

class JdbcTransitionTest {
    @SpringBootConfiguration(proxyBeanMethods = false)
    @EnableAutoConfiguration
    static class Application {}

    @Test
    void jdbcStarterResolvesTheMovedClassWithoutTheBetaImport() throws URISyntaxException {
        var type = DataSourceAutoConfiguration.class;
        var jar = Path.of(type.getProtectionDomain().getCodeSource().getLocation().toURI());
        assertEquals("spring-boot-jdbc-" + System.getProperty("boot.version") + ".jar", jar.getFileName().toString());
        assertNull(type.getClassLoader().getResource(
                "org/springframework/boot/autoconfigure/jdbc/DataSourceAutoConfiguration.class"));
    }

    @Test
    void bootConfiguredAccessLogKeepsOnlyCommittedEvents() throws SQLException {
        try (var context = SpringApplication.run(Application.class)) {
            var dataSource = context.getBean(DataSource.class);
            var log = context.getBean(AccessLog.class);
            var transactions = context.getBean(TransactionTemplate.class);
            assertSame(dataSource, log.jdbc().getDataSource());
            try (var connection = dataSource.getConnection()) {
                assertTrue(connection.getMetaData().getURL().startsWith("jdbc:h2:mem:"));
            }
            log.jdbc().execute("""
                    create table access_log (
                        event_id bigint generated always as identity primary key,
                        account_name varchar(64) not null,
                        event_name varchar(64) not null
                    )
                    """);
            transactions.executeWithoutResult(status -> {
                log.recordEvent("민원실", "열람");
                log.recordEvent("기록실", "보관");
            });
            transactions.executeWithoutResult(status -> {
                log.recordEvent("민원실", "수정");
                assertEquals(List.of("열람", "수정"), log.history("민원실"));
                status.setRollbackOnly();
            });
            assertEquals(List.of("열람"), log.history("민원실"));
            assertEquals(List.of("보관"), log.history("기록실"));
        }
    }
}
