package org.egovframe.backport.portal;

import java.io.IOException;
import java.io.UncheckedIOException;
import java.util.List;

import javax.sql.DataSource;

import org.springframework.core.io.ByteArrayResource;
import org.springframework.core.io.ClassPathResource;
import org.springframework.dao.DataAccessException;
import org.springframework.jdbc.core.ConnectionCallback;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.jdbc.datasource.DataSourceTransactionManager;
import org.springframework.jdbc.datasource.init.ResourceDatabasePopulator;
import org.springframework.transaction.support.TransactionTemplate;

import static java.nio.charset.StandardCharsets.UTF_8;

final class PortalSchema {
    private PortalSchema() {
    }

    static void migrate(DataSource source) {
        checkSchema(source, true);
    }

    static void verifyCurrent(DataSource source) {
        checkSchema(source, false);
    }

    private static void checkSchema(DataSource source, boolean allowMigration) {
        var jdbc = new JdbcTemplate(source);
        var transaction = new TransactionTemplate(new DataSourceTransactionManager(source));
        transaction.setReadOnly(!allowMigration);
        try {
            transaction.executeWithoutResult(status -> {
                String product = jdbc.execute((ConnectionCallback<String>) connection ->
                        connection.getMetaData().getDatabaseProductName());
                String schema = switch (product) {
                    case "H2", "PostgreSQL" -> "current_schema()";
                    case "MySQL", "MariaDB" -> "database()";
                    default -> throw new IllegalStateException("지원하지 않는 포털 DB: " + product);
                };
                // 버전 정보가 사라진 DB나 DDL이 일부만 반영된 DB를 새 DB로 오인하지 않는다.
                if (allowMigration && jdbc.queryForObject(
                        "select count(*) from information_schema.tables where table_schema = " + schema, Long.class) == 0) {
                    script(source, product, "portal-security.sql");
                    script(source, product, "portal-work.sql");
                }
                // 버전 행이 여러 개면 단일 값을 읽는 경로우회가 통과시키므로 전체 집합을 검사한다.
                var versions = jdbc.queryForList("select version from portal_schema", Integer.class);
                if (versions.size() != 1) {
                    throw new IllegalStateException("포털 스키마 버전 정보가 정상이 아닙니다: " + versions);
                }
                Integer version = versions.get(0);
                if (!Integer.valueOf(1).equals(version) && !Integer.valueOf(2).equals(version)
                        && !Integer.valueOf(3).equals(version)) {
                    throw new IllegalStateException("지원하지 않는 포털 스키마 버전: " + version);
                }
                checkBase(jdbc);
                if (allowMigration && Integer.valueOf(1).equals(version)) {
                    script(source, product, "portal-upgrade.sql");
                    // MySQL 계열과 H2의 DDL은 암묵적으로 커밋되므로 모든 확인을 마친 뒤에만 버전을 올린다.
                    if (jdbc.update("update portal_schema set version = 2 where version = 1") != 1) {
                        throw new IllegalStateException("이행 중 포털 스키마 버전이 변경됐습니다.");
                    }
                }
                // 버전 1에서 온 DB도 같은 이행에서 버전 3까지 올린다. 다시 읽지 않는다.
                if (allowMigration && (Integer.valueOf(1).equals(version) || Integer.valueOf(2).equals(version))) {
                    script(source, product, "portal-replay.sql");
                    if (jdbc.update("update portal_schema set version = 3 where version = 2") != 1) {
                        throw new IllegalStateException("이행 중 포털 스키마 버전이 변경됐습니다.");
                    }
                }
                checkUpgrade(jdbc, product);
            });
        } catch (DataAccessException ex) {
            throw new IllegalStateException("포털 스키마 또는 버전 정보를 확인할 수 없습니다.", ex);
        }
    }

    private static void checkBase(JdbcTemplate jdbc) {
        jdbc.execute("select user_id, password, enabled from users where 1 = 0");
        jdbc.execute("select user_id, authority from authorities where 1 = 0");
        jdbc.execute("select child_role, parent_role from roles_hierarchy where 1 = 0");
        jdbc.execute("select resource_id, resource_type, resource_pattern, sort_order from secured_resources where 1 = 0");
        jdbc.execute("select resource_id, authority from secured_resources_role where 1 = 0");
        jdbc.execute("select id, applicant, title, status, approved_by from work_request where 1 = 0");
    }

    private static void checkUpgrade(JdbcTemplate jdbc, String product) {
        // SELECT 전용 계정에서 제약 목록이 비어도 추가 권한 없이 실제 고유 키를 확인한다.
        String keyQuery = switch (product) {
            case "PostgreSQL" -> """
                select a.attname
                from pg_catalog.pg_constraint c
                cross join lateral unnest(c.conkey) with ordinality as k(attnum, position_no)
                join pg_catalog.pg_attribute a on a.attrelid = c.conrelid and a.attnum = k.attnum
                where c.conrelid = 'work_request'::regclass
                  and c.contype = 'u' and c.conname = 'work_request_key'
                order by k.position_no
                """;
            case "MySQL", "MariaDB" -> """
                select case when sub_part is null then lower(column_name) end
                from information_schema.statistics
                where table_schema = database() and table_name = 'work_request'
                  and index_name = 'work_request_key' and non_unique = 0
                order by seq_in_index
                """;
            default -> """
                select lower(k.column_name)
                from information_schema.table_constraints c
                join information_schema.key_column_usage k
                  on k.table_schema = c.table_schema and k.table_name = c.table_name
                 and k.constraint_name = c.constraint_name
                where c.table_schema = current_schema() and lower(c.table_name) = 'work_request'
                  and c.constraint_type = 'UNIQUE' and lower(c.constraint_name) = 'work_request_key'
                order by k.ordinal_position
                """;
        };
        var key = jdbc.queryForList(keyQuery, String.class);
        if (!key.equals(List.of("applicant", "request_key"))) {
            throw new IllegalStateException("신청자별 중복 신청 방지 제약 조건이 올바르지 않습니다.");
        }
        jdbc.execute("select request_id, filename, content from work_attachment where 1 = 0");
        jdbc.execute("select id, request_id, actor, action, created_at from work_audit where 1 = 0");
        jdbc.execute("select report_day, pending_count, approved_count from work_summary where 1 = 0");
        jdbc.execute("select id, actor, action, title, request_key, request_id, filename, content, created_at "
                + "from pending_request where 1 = 0");
    }

    private static void script(DataSource source, String product, String name) {
        var resource = new ClassPathResource(name);
        var populator = new ResourceDatabasePopulator();
        populator.setSqlScriptEncoding(UTF_8.name());
        if (product.equals("H2") || name.equals("portal-security.sql")) {
            populator.addScript(resource);
        } else {
            try {
                String sql = resource.getContentAsString(UTF_8);
                sql = product.equals("PostgreSQL") ? sql.replace("content blob", "content bytea")
                        : sql.replace("generated always as identity", "auto_increment")
                                .replace("content blob", "content mediumblob")
                                .replace("request_key varchar(64)", "request_key varchar(64) character set ascii collate ascii_bin");
                populator.addScript(new ByteArrayResource(sql.getBytes(UTF_8), name));
            } catch (IOException ex) {
                throw new UncheckedIOException(name, ex);
            }
        }
        populator.execute(source);
    }
}
