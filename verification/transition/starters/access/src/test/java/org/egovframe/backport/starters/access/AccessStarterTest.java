package org.egovframe.backport.starters.access;

import java.sql.DriverManager;
import java.sql.SQLException;
import java.util.List;
import java.util.Map;
import java.util.UUID;

import org.egovframe.boot.access.bean.AuthorityResourceMetadata;
import org.egovframe.boot.access.service.EgovAccessService;
import org.junit.jupiter.api.Test;
import org.springframework.boot.SpringBootConfiguration;
import org.springframework.boot.autoconfigure.EnableAutoConfiguration;
import org.springframework.boot.test.context.runner.ApplicationContextRunner;

import static org.assertj.core.api.Assertions.assertThat;
import static org.junit.jupiter.api.Assertions.assertEquals;

class AccessStarterTest {
    @SpringBootConfiguration(proxyBeanMethods = false)
    @EnableAutoConfiguration
    static class Application {}

    private final ApplicationContextRunner app = new ApplicationContextRunner()
            .withUserConfiguration(Application.class)
            .withPropertyValues("org.egovframe.access.global-authen=session");

    private static void assertDisabled(ApplicationContextRunner runner) {
        runner.run(context -> assertThat(context).hasNotFailed()
                .doesNotHaveBean(EgovAccessService.class)
                .doesNotHaveBean(AuthorityResourceMetadata.class));
    }

    @Test
    void absentAuthDoesNotLoadSessionQueries() {
        assertDisabled(app);
    }

    @Test
    void securityModeDoesNotLoadSessionQueries() {
        assertDisabled(app.withPropertyValues("Globals.Auth=security"));
    }

    @Test
    void sessionLoadsAndRefreshesUserRolesAndRoutes() throws SQLException {
        String url = "jdbc:h2:mem:access_" + UUID.randomUUID();
        // 스타터가 기동 중 조회하므로 먼저 같은 메모리 DB에 자료를 넣고 연결을 유지한다.
        try (var db = DriverManager.getConnection(url, "sa", ""); var sql = db.createStatement()) {
            sql.execute("create table access_routes (user_id varchar(32), role_id varchar(32), route varchar(64))");
            sql.executeUpdate("insert into access_routes values ('민원실', 'ROLE_READ', '/records/**')");
            app.withPropertyValues(
                    "Globals.Auth=session",
                    "spring.datasource.url=" + url,
                    "spring.datasource.username=sa",
                    "org.egovframe.access.sql-authority-user="
                            + "select user_id as \"userid\", role_id as \"authority\" from access_routes",
                    "org.egovframe.access.sql-role-and-url="
                            + "select role_id as \"authority\", route as \"url\" from access_routes")
                    .run(context -> {
                        assertThat(context).hasNotFailed();
                        var service = context.getBean(EgovAccessService.class);
                        var metadata = context.getBean(AuthorityResourceMetadata.class);
                        assertSnapshot("ROLE_READ", "/records/**");

                        sql.executeUpdate("update access_routes set role_id = 'ROLE_WRITE', route = '/drafts/**'");
                        assertEquals(List.of(Map.of("userid", "민원실", "authority", "ROLE_WRITE")),
                                service.getAuthorityUser());
                        assertEquals(List.of(Map.of("authority", "ROLE_WRITE", "url", "/drafts/**")),
                                service.getRoleAndUrl());
                        assertSnapshot("ROLE_READ", "/records/**");
                        metadata.reload();
                        assertSnapshot("ROLE_WRITE", "/drafts/**");
                    });
        } finally {
            AuthorityResourceMetadata.setAuthorityList(null);
            AuthorityResourceMetadata.setResourceMap(null);
        }
    }

    private static void assertSnapshot(String role, String route) {
        assertEquals(List.of(Map.of("userid", "민원실", "authority", role)),
                AuthorityResourceMetadata.getAuthorityList());
        assertEquals(List.of(Map.of("authority", role, "url", route)),
                AuthorityResourceMetadata.getResourceMap());
    }
}
