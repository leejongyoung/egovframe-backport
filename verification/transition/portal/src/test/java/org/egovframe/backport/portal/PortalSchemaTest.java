package org.egovframe.backport.portal;

import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.Test;
import org.springframework.core.io.ClassPathResource;
import org.springframework.dao.DataIntegrityViolationException;
import org.springframework.dao.DuplicateKeyException;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.jdbc.datasource.embedded.EmbeddedDatabase;
import org.springframework.jdbc.datasource.embedded.EmbeddedDatabaseBuilder;
import org.springframework.jdbc.datasource.embedded.EmbeddedDatabaseType;
import org.springframework.jdbc.datasource.init.ResourceDatabasePopulator;

import static java.nio.charset.StandardCharsets.UTF_8;
import static org.junit.jupiter.api.Assertions.assertArrayEquals;
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

class PortalSchemaTest {
    private final EmbeddedDatabase db = new EmbeddedDatabaseBuilder().generateUniqueName(true)
            .setType(EmbeddedDatabaseType.H2).build();
    private final JdbcTemplate jdbc = new JdbcTemplate(db);

    @AfterEach
    void close() {
        db.shutdown();
    }

    private void installV1() {
        var scripts = new ResourceDatabasePopulator(new ClassPathResource("portal-security.sql"),
                new ClassPathResource("portal-work.sql"));
        scripts.setSqlScriptEncoding(UTF_8.name());
        scripts.execute(db);
    }

    @Test
    void freshInstallEnforcesKeysAndKeepsChangesAcrossRestarts() {
        PortalSchema.migrate(db);
        assertEquals(5, jdbc.queryForObject("select count(*) from work_request", Integer.class));
        jdbc.update("delete from work_request where id = 1");
        String apply = "insert into work_request (applicant, title, request_key) values (?, '공고', 'a')";
        jdbc.update(apply, "editor");
        assertThrows(DuplicateKeyException.class, () -> jdbc.update(apply, "editor"));
        jdbc.update(apply, "branch");
        byte[] content = {0, 1, -1};
        jdbc.update("insert into work_attachment (request_id, filename, content) values (6, '사진', ?)", content);
        jdbc.update("insert into work_audit (request_id, actor, action) values (6, 'editor', 'APPLY')");
        jdbc.update("insert into work_summary values (current_date, 4, 2)");
        assertThrows(DataIntegrityViolationException.class, () -> jdbc.update("delete from work_request where id = 6"));

        PortalSchema.migrate(db);
        assertEquals(3, jdbc.queryForObject("select version from portal_schema", Integer.class));
        assertEquals(0, jdbc.queryForObject("select count(*) from work_request where id = 1", Integer.class));
        assertArrayEquals(content, jdbc.queryForObject("select content from work_attachment where request_id = 6", byte[].class));
        assertEquals("APPLY", jdbc.queryForObject("select action from work_audit where created_at is not null", String.class));
        assertEquals(4, jdbc.queryForObject("select pending_count from work_summary", Integer.class));
    }

    @Test
    void upgradePreservesRequestsAuthoritiesAndIdentity() {
        installV1();
        jdbc.update("insert into users values ('library', 'test', true)");
        jdbc.update("insert into authorities values ('library', 'ROLE_EDITOR')");
        jdbc.update("insert into work_request (applicant, title) values ('library', '기존 신청')");
        jdbc.update("update work_request set status = 'APPROVED', approved_by = 'manager' where id = 3");

        PortalSchema.migrate(db);
        assertEquals(3, jdbc.queryForObject("select version from portal_schema", Integer.class));
        assertEquals("ROLE_EDITOR", jdbc.queryForObject("select authority from authorities where user_id = 'library'", String.class));
        assertEquals("manager", jdbc.queryForObject("select approved_by from work_request where id = 3", String.class));
        assertEquals("기존 신청", jdbc.queryForObject("select title from work_request where id = 6 and request_key is null", String.class));
        jdbc.update("insert into work_request (applicant, title) values ('library', '추가 신청')");
        assertEquals("추가 신청", jdbc.queryForObject("select title from work_request where id = 7", String.class));
    }

    @Test
    void missingVersionTableDoesNotReinitializeExistingRequests() {
        PortalSchema.migrate(db);
        jdbc.update("update work_request set title = '유지할 제목' where id = 2");
        jdbc.execute("drop table portal_schema");
        assertThrows(IllegalStateException.class, () -> PortalSchema.migrate(db));
        assertEquals("유지할 제목", jdbc.queryForObject("select title from work_request where id = 2", String.class));
    }

    @Test
    void invalidOrAmbiguousVersionCannotTriggerUpgrade() {
        installV1();
        jdbc.update("delete from portal_schema");
        assertThrows(IllegalStateException.class, () -> PortalSchema.migrate(db));
        jdbc.update("insert into portal_schema values (0)");
        assertThrows(IllegalStateException.class, () -> PortalSchema.migrate(db));
        jdbc.update("update portal_schema set version = 4");
        assertThrows(IllegalStateException.class, () -> PortalSchema.migrate(db));
        assertEquals(4, jdbc.queryForObject("select version from portal_schema", Integer.class));
        jdbc.update("insert into portal_schema values (1)");
        assertThrows(IllegalStateException.class, () -> PortalSchema.migrate(db));
        assertEquals(0, jdbc.queryForObject("select count(*) from information_schema.columns "
                + "where table_name = 'WORK_REQUEST' and column_name = 'REQUEST_KEY'", Integer.class));
    }

    @Test
    void brokenBaseDoesNotAdvanceVersion() {
        installV1();
        jdbc.execute("alter table authorities drop column authority");
        assertThrows(IllegalStateException.class, () -> PortalSchema.migrate(db));
        assertEquals(1, jdbc.queryForObject("select version from portal_schema", Integer.class));
    }

    @Test
    void missingDuplicateGuardBlocksStartupEvenWithBothColumnsPresent() {
        PortalSchema.migrate(db);
        jdbc.execute("alter table work_request drop constraint work_request_key");
        assertThrows(IllegalStateException.class, () -> PortalSchema.migrate(db));
    }

    @Test
    void currentVersionCannotHideMissingAuditHistory() {
        PortalSchema.migrate(db);
        jdbc.execute("drop table work_audit");
        assertThrows(IllegalStateException.class, () -> PortalSchema.migrate(db));
        assertEquals(0, jdbc.queryForObject("select count(*) from information_schema.tables "
                + "where table_name = 'WORK_AUDIT'", Integer.class));
    }

    @Test
    void currentVersionCannotHidePendingWriteRecords() {
        PortalSchema.migrate(db);
        jdbc.execute("drop table pending_request");
        assertThrows(IllegalStateException.class, () -> PortalSchema.migrate(db));
        assertEquals(0, jdbc.queryForObject("select count(*) from information_schema.tables "
                + "where table_name = 'PENDING_REQUEST'", Integer.class));
    }

    @Test
    void versionTwoUpgradeAddsQueueWithoutTouchingRequests() {
        installV1();
        jdbc.update("insert into work_request (applicant, title) values ('library', '기존 신청')");
        // 버전 2는 이미 1차 이행이 끝난 DB다. 중복 신청 방지 열과 제약도 함께 있다.
        var upgrade = new org.springframework.jdbc.datasource.init.ResourceDatabasePopulator(
                new org.springframework.core.io.ClassPathResource("portal-upgrade.sql"));
        upgrade.setSqlScriptEncoding("UTF-8");
        upgrade.execute(db);
        jdbc.update("update portal_schema set version = 2");
        PortalSchema.migrate(db);
        assertEquals(3, jdbc.queryForObject("select version from portal_schema", Integer.class));
        assertEquals("기존 신청", jdbc.queryForObject("select title from work_request where id = 6", String.class));
        jdbc.update("insert into pending_request (actor, action, title, request_key) values ('editor', 'APPLY', '대기 신청', 'key-1')");
        assertEquals(1, jdbc.queryForObject("select count(*) from pending_request where action = 'APPLY'", Integer.class));
    }
}
