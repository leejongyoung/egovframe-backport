package org.egovframe.backport.portal;

import java.util.List;

import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.Test;
import org.springframework.core.io.ClassPathResource;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.jdbc.datasource.embedded.EmbeddedDatabase;
import org.springframework.jdbc.datasource.embedded.EmbeddedDatabaseBuilder;
import org.springframework.jdbc.datasource.embedded.EmbeddedDatabaseType;
import org.springframework.jdbc.datasource.init.ResourceDatabasePopulator;

import static java.nio.charset.StandardCharsets.UTF_8;
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

class ReadOnlySchemaTest {
    private final EmbeddedDatabase db = new EmbeddedDatabaseBuilder().generateUniqueName(true)
            .setType(EmbeddedDatabaseType.H2).build();
    private final JdbcTemplate jdbc = new JdbcTemplate(db);

    @AfterEach
    void close() {
        db.shutdown();
    }

    private List<String> snapshot() {
        // 파일을 만들지 않고 H2의 테이블·제약·식별자 상태와 전체 행을 함께 비교한다.
        return jdbc.queryForList("script nopasswords nosettings", String.class);
    }

    private void assertRejectedWithoutChanges() {
        var before = snapshot();
        assertThrows(IllegalStateException.class, () -> PortalSchema.verifyCurrent(db));
        assertEquals(before, snapshot());
    }

    @Test
    void emptyDatabaseIsNotInitialized() {
        assertRejectedWithoutChanges();
    }

    @Test
    void versionOneIsNotUpgraded() {
        var scripts = new ResourceDatabasePopulator(new ClassPathResource("portal-security.sql"),
                new ClassPathResource("portal-work.sql"));
        scripts.setSqlScriptEncoding(UTF_8.name());
        scripts.execute(db);
        jdbc.update("insert into work_request (applicant, title) values ('editor', '이행 전 신청')");
        assertRejectedWithoutChanges();
    }

    @Test
    void currentSchemaKeepsExistingDataAndDoesNotReseed() {
        PortalSchema.migrate(db);
        jdbc.update("delete from work_request where id = 1");
        jdbc.update("update work_request set request_key = 'original' where id = 3");
        jdbc.update("insert into work_attachment values (3, '원본', ?)", new byte[] {0, 1, -1});
        jdbc.update("insert into work_audit (request_id, actor, action) values (3, 'editor', 'APPLY')");
        var before = snapshot();
        PortalSchema.verifyCurrent(db);
        assertEquals(before, snapshot());
    }

    @Test
    void invalidVersionRecordsAreNotRewritten() {
        PortalSchema.migrate(db);
        // 잘못된 버전 행이 공존해도 거부만 하고 덮어쓰지 않는다.
        jdbc.update("insert into portal_schema values (4)");
        assertRejectedWithoutChanges();
        jdbc.update("insert into portal_schema values (2)");
        assertRejectedWithoutChanges();
        jdbc.update("delete from portal_schema where version = 4");
        assertRejectedWithoutChanges();
        jdbc.update("delete from portal_schema");
        assertRejectedWithoutChanges();
        jdbc.execute("drop table portal_schema");
        assertRejectedWithoutChanges();
    }

    @Test
    void currentVersionCannotHideIncorrectDuplicateGuard() {
        PortalSchema.migrate(db);
        jdbc.execute("alter table work_request drop constraint work_request_key");
        jdbc.execute("alter table work_request add constraint work_request_key unique (request_key)");
        assertRejectedWithoutChanges();
    }

    @Test
    void missingBaseColumnIsNotRepaired() {
        PortalSchema.migrate(db);
        jdbc.execute("alter table authorities drop column authority");
        assertRejectedWithoutChanges();
    }

    @Test
    void missingHistoryIsNotRecreated() {
        PortalSchema.migrate(db);
        jdbc.execute("drop table work_audit");
        assertRejectedWithoutChanges();
    }
}
