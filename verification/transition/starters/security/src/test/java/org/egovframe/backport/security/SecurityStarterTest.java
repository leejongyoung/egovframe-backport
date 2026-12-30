package org.egovframe.backport.security;

import java.security.Principal;
import java.util.List;
import java.util.Map;
import java.util.UUID;

import jakarta.servlet.Filter;
import jakarta.servlet.http.HttpServletRequest;
import org.egovframe.boot.security.EgovIdSaltSha256PasswordEncoder;
import org.egovframe.boot.security.EgovMultipleRoleAuthorizationManager;
import org.egovframe.boot.security.bean.EgovReloadableFilterInvocationSecurityMetadataSource;
import org.egovframe.boot.security.userdetails.EgovUserDetails;
import org.junit.jupiter.api.Test;
import org.springframework.boot.autoconfigure.EnableAutoConfiguration;
import org.springframework.boot.test.context.runner.WebApplicationContextRunner;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.context.annotation.Primary;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.jdbc.datasource.embedded.EmbeddedDatabase;
import org.springframework.jdbc.datasource.embedded.EmbeddedDatabaseBuilder;
import org.springframework.jdbc.datasource.embedded.EmbeddedDatabaseType;
import org.springframework.mock.web.MockHttpServletRequest;
import org.springframework.mock.web.MockHttpSession;
import org.springframework.security.access.hierarchicalroles.RoleHierarchy;
import org.springframework.security.authentication.AuthenticationManager;
import org.springframework.security.authentication.UsernamePasswordAuthenticationToken;
import org.springframework.security.crypto.bcrypt.BCryptPasswordEncoder;
import org.springframework.security.crypto.password.PasswordEncoder;
import org.springframework.security.web.access.intercept.RequestAuthorizationContext;
import org.springframework.security.web.csrf.CsrfToken;
import org.springframework.test.web.servlet.setup.MockMvcBuilders;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;
import tools.jackson.databind.json.JsonMapper;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertInstanceOf;
import static org.junit.jupiter.api.Assertions.assertTrue;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.content;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.forwardedUrl;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

class SecurityStarterTest {
    @Configuration(proxyBeanMethods = false)
    @EnableAutoConfiguration
    @RestController
    static class Application {
        @Bean(destroyMethod = "shutdown")
        @Primary
        EmbeddedDatabase dataSource() {
            return new EmbeddedDatabaseBuilder().generateUniqueName(true).setType(EmbeddedDatabaseType.H2)
                    .addScript("classpath:security.sql").build();
        }

        @GetMapping("/public/form")
        String form(HttpServletRequest request) {
            return ((CsrfToken) request.getAttribute(CsrfToken.class.getName())).getToken();
        }

        @GetMapping("/draft")
        String draft(Principal principal) {
            return principal.getName();
        }
    }

    private final WebApplicationContextRunner application = new WebApplicationContextRunner()
            .withUserConfiguration(Application.class)
            .withPropertyValues("Globals.Auth=security", "org.egovframe.security.csrf=true",
                    "org.egovframe.security.jdbc-users-by-username-query="
                            + "select user_id, password, enabled from users where user_id = ?",
                    "org.egovframe.security.sql-hierarchical-roles="
                            + "select child_role as child, parent_role as parent from roles_hierarchy");

    private static void addEditor(JdbcTemplate jdbc, String encoded) {
        jdbc.update("insert into users values ('editor', ?, true)", encoded);
        jdbc.update("insert into authorities values ('editor', 'ROLE_EDITOR')");
    }

    @Test
    void formLoginGrantsInheritedRoleUntilUrlPolicyReload() {
        application.run(context -> {
            var jdbc = new JdbcTemplate(context.getBean("dataSource", EmbeddedDatabase.class));
            var encoder = assertInstanceOf(BCryptPasswordEncoder.class, context.getBean(PasswordEncoder.class));
            String password = UUID.randomUUID().toString();
            addEditor(jdbc, encoder.encode(password));
            var mvc = MockMvcBuilders.webAppContextSetup(context)
                    .addFilters(context.getBean("springSecurityFilterChain", Filter.class)).build();
            var form = mvc.perform(get("/public/form")).andExpect(status().isOk()).andReturn();
            var login = mvc.perform(post("/loginProcess")
                            .session((MockHttpSession) form.getRequest().getSession(false))
                            .param("_csrf", form.getResponse().getContentAsString())
                            .param("username", "editor").param("password", password))
                    .andExpect(status().is3xxRedirection()).andReturn();
            var session = (MockHttpSession) login.getRequest().getSession(false);
            mvc.perform(get("/draft").session(session))
                    .andExpect(status().isOk()).andExpect(content().string("editor"));

            jdbc.update("update secured_resources_role set authority = 'ROLE_APPROVER' where resource_id = 1");
            context.getBean(EgovReloadableFilterInvocationSecurityMetadataSource.class).reload();
            mvc.perform(get("/draft").session(session)).andExpect(forwardedUrl("/accessDenied"));
        });
    }

    @Test
    void jsonMapperRoundTripsPayloadWithoutCheckedExceptions() {
        application.run(context -> {
            var mapper = JsonMapper.builderWithJackson2Defaults().build();
            var json = mapper.writeValueAsString(Map.of("userId", "editor", "roles", List.of("ROLE_EDITOR")));
            assertEquals("{\"roles\":[\"ROLE_EDITOR\"],\"userId\":\"editor\"}", json);
            var back = mapper.readValue(json, Map.class);
            assertEquals("editor", back.get("userId"));
            assertEquals(List.of("ROLE_EDITOR"), back.get("roles"));
        });
    }

    @Test
    void idSaltProviderLoadsJdbcPrincipalForMultipleRoleDecisions() {
        application.withPropertyValues("org.egovframe.security.hash=egov-sha256").run(context -> {
            var jdbc = new JdbcTemplate(context.getBean("dataSource", EmbeddedDatabase.class));
            var encoder = assertInstanceOf(EgovIdSaltSha256PasswordEncoder.class, context.getBean(PasswordEncoder.class));
            String password = UUID.randomUUID().toString();
            addEditor(jdbc, encoder.encode(password, "editor"));
            var editor = context.getBean(AuthenticationManager.class).authenticate(
                    UsernamePasswordAuthenticationToken.unauthenticated("editor", password));
            assertInstanceOf(EgovUserDetails.class, editor.getPrincipal());
            var hierarchy = context.getBean(RoleHierarchy.class);
            var request = new RequestAuthorizationContext(new MockHttpServletRequest("GET", "/draft"));
            var read = new EgovMultipleRoleAuthorizationManager(List.of("ROLE_APPROVER", "ROLE_READER"), hierarchy);
            var approve = new EgovMultipleRoleAuthorizationManager(List.of("ROLE_APPROVER", "ROLE_ADMIN"), hierarchy);
            assertTrue(read.authorize(() -> editor, request).isGranted());
            assertFalse(approve.authorize(() -> editor, request).isGranted());
        });
    }
}
