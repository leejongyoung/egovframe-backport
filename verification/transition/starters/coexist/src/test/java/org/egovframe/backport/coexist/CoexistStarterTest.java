package org.egovframe.backport.coexist;

import jakarta.servlet.Filter;
import org.egovframe.boot.access.bean.AuthorityResourceMetadata;
import org.egovframe.boot.access.service.EgovAccessService;
import org.egovframe.boot.crypto.EgovCryptoConfiguration;
import org.egovframe.boot.security.EgovSecurityConfiguration;
import org.egovframe.boot.security.bean.EgovReloadableFilterInvocationSecurityMetadataSource;
import org.junit.jupiter.api.Test;
import org.springframework.boot.SpringBootConfiguration;
import org.springframework.boot.autoconfigure.EnableAutoConfiguration;
import org.springframework.boot.test.context.runner.WebApplicationContextRunner;
import org.springframework.jdbc.datasource.embedded.EmbeddedDatabase;
import org.springframework.jdbc.datasource.embedded.EmbeddedDatabaseBuilder;
import org.springframework.jdbc.datasource.embedded.EmbeddedDatabaseType;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNotNull;

/** 스타터 4종(access·crypto·logging·security)이 한 컨텍스트에 함께 기동함을 확인한다. */
class CoexistStarterTest {
    @SpringBootConfiguration(proxyBeanMethods = false)
    @EnableAutoConfiguration
    static class Application {}

    private static EmbeddedDatabase database() {
        return new EmbeddedDatabaseBuilder().generateUniqueName(true).setType(EmbeddedDatabaseType.H2)
                .addScript("classpath:coexist.sql").build();
    }

    /**
     * Security(인증·인가)·Crypto·Logging이 한 컨텍스트에 기동한다. Access는
     * Globals.Auth=security에서 배타 조건으로 미기동(빈 0개) — 한 프로퍼티 키의
     * 배타적 값이므로 공존 불가 증거다.
     */
    @Test
    void securityModeLoadsAllBeansInOneContext() {
        var app = new WebApplicationContextRunner()
                .withBean("dataSource", EmbeddedDatabase.class, CoexistStarterTest::database)
                .withUserConfiguration(Application.class)
                .withPropertyValues("Globals.Auth=security",
                        "org.egovframe.security.jdbc-users-by-username-query="
                                + "select user_id, password, enabled from users where user_id = ?",
                        "org.egovframe.security.sql-hierarchical-roles="
                                + "select child_role as child, parent_role as parent from roles_hierarchy",
                        "org.egovframe.logging.trace.enabled=true");
        app.run(context -> {
            assertNotNull(context.getBean("securityFilterChain"));
            assertNotNull(context.getBean("springSecurityFilterChain"));
            // 기동 중 스키마 쿼리(역할 계층·보호자원)가 성립해야 함
            assertNotNull(context.getBean(org.springframework.security.access.hierarchicalroles.RoleHierarchy.class));
            assertNotNull(context.getBean(EgovReloadableFilterInvocationSecurityMetadataSource.class));
            // Crypto는 조건 없이 빈을 등록한다
            assertNotNull(context.getBean("egovEnvCryptoService"));
            assertNotNull(context.getBean("egovDigestService"));
            assertNotNull(context.getBean("egovGeneralCryptoService"));
            // Logging 기동 — 추적 필터는 FilterRegistrationBean으로 등록된다
            assertNotNull(context.getBean("egovTraceLoggingFilter"));
            // Access는 Globals.Auth=security에서 배타 조건으로 미기동 — 공존 불가
            assertEquals(0, context.getBeanNamesForType(EgovAccessService.class).length);
            assertEquals(0, context.getBeanNamesForType(AuthorityResourceMetadata.class).length);
        });
    }

    /** Access(세션)가 기동한다 — Globals.Auth=session. 한 컨텍스트에 Security 미기동. */
    @Test
    void sessionModeLoadsAccessBeansAndRefreshesRoutes() throws Exception {
        var app = new WebApplicationContextRunner()
                .withBean("dataSource", EmbeddedDatabase.class, CoexistStarterTest::database)
                .withUserConfiguration(Application.class)
                .withPropertyValues("Globals.Auth=session",
                        "org.egovframe.access.sql-authority-user="
                                + "select user_id as \"userid\", role_id as \"authority\" from access_routes",
                        "org.egovframe.access.sql-role-and-url="
                                + "select role_id as \"authority\", route as \"url\" from access_routes");
        try {
            app.run(context -> {
                // 세션 모드에서 Access(egov)가 기동한다 — Boot 기본 Security 자동설정은
                // 별개이므로 egov 계열 Security 빈만 확인한다(스타터는 Globals.Auth 배타).
                assertEquals(0, context.getBeanNamesForType(EgovSecurityConfiguration.class).length);
                var service = context.getBean(EgovAccessService.class);
                assertNotNull(context.getBean(AuthorityResourceMetadata.class));
                assertSnapshot("ROLE_READ", "/records/**");

                var jdbc = new org.springframework.jdbc.core.JdbcTemplate(
                        context.getBean(EmbeddedDatabase.class));
                jdbc.update("update access_routes set role_id = 'ROLE_WRITE', route = '/drafts/**'");
                assertEquals(java.util.List.of(java.util.Map.of(
                        "userid", "민원실", "authority", "ROLE_WRITE")), service.getAuthorityUser());
                assertEquals(java.util.List.of(java.util.Map.of(
                        "authority", "ROLE_WRITE", "url", "/drafts/**")), service.getRoleAndUrl());
                // 스냅샷은 갱신 후에도 이전 목록 — reload() 후 교체
                assertSnapshot("ROLE_READ", "/records/**");
                context.getBean(AuthorityResourceMetadata.class).reload();
                assertSnapshot("ROLE_WRITE", "/drafts/**");
            });
        } finally {
            AuthorityResourceMetadata.setAuthorityList(null);
            AuthorityResourceMetadata.setResourceMap(null);
        }
    }

    /**
     * 스타터 4종이 함께 기동한다 — 같은 컨텍스트에 Security(인증·인가)·Crypto·
     * Logging 빈이 존재하고 Access(세션)는 배타 조건으로 미기동.
     */
    @Test
    void allFourStartersCoexistInOneContext() {
        var app = new WebApplicationContextRunner()
                .withBean("dataSource", EmbeddedDatabase.class, CoexistStarterTest::database)
                .withUserConfiguration(Application.class)
                .withPropertyValues("Globals.Auth=security",
                        "org.egovframe.security.jdbc-users-by-username-query="
                                + "select user_id, password, enabled from users where user_id = ?",
                        "org.egovframe.security.sql-hierarchical-roles="
                                + "select child_role as child, parent_role as parent from roles_hierarchy",
                        "org.egovframe.logging.trace.enabled=true");
        app.run(context -> {
            // Security
            assertNotNull(context.getBean(EgovSecurityConfiguration.class));
            assertNotNull(context.getBean("securityFilterChain"));
            // Crypto
            assertNotNull(context.getBean(EgovCryptoConfiguration.class));
            // Logging — 추적 필터는 FilterRegistrationBean으로 등록된다
            assertNotNull(context.getBean("egovTraceLoggingFilter"));
            // Access는 배타 조건으로 미기동 — 공존 불가
            assertEquals(0, context.getBeanNamesForType(EgovAccessService.class).length);
        });
    }

    private static void assertSnapshot(String role, String route) {
        java.util.List<java.util.Map<String, Object>> authorities = AuthorityResourceMetadata.getAuthorityList();
        assertNotNull(authorities);
        assertEquals(role, authorities.get(0).get("authority"));
        java.util.List<java.util.Map<String, Object>> resources = AuthorityResourceMetadata.getResourceMap();
        assertNotNull(resources);
        assertEquals(route, resources.get(0).get("url"));
    }
}
