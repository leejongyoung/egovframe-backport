package org.egovframe.backport.portal;

import java.util.UUID;

import com.jayway.jsonpath.JsonPath;
import jakarta.servlet.Filter;
import org.junit.jupiter.api.Test;
import org.springframework.boot.SpringBootVersion;
import org.springframework.boot.builder.SpringApplicationBuilder;
import org.springframework.context.ConfigurableApplicationContext;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.jdbc.datasource.DataSourceTransactionManager;
import org.springframework.jdbc.datasource.embedded.EmbeddedDatabaseBuilder;
import org.springframework.jdbc.datasource.embedded.EmbeddedDatabaseType;
import org.springframework.mock.env.MockEnvironment;
import org.springframework.mock.web.MockHttpSession;
import org.springframework.security.crypto.bcrypt.BCryptPasswordEncoder;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.web.servlet.setup.MockMvcBuilders;
import org.springframework.web.context.WebApplicationContext;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.forwardedUrl;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.redirectedUrl;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

class SessionTest {
    private final String password = UUID.randomUUID().toString();

    private ConfigurableApplicationContext start() {
        return new SpringApplicationBuilder(PortalApplication.class).properties(StarterBindings.defaults())
                .run("--server.port=0", "--portal.demoPassword=" + password);
    }

    private static MockMvc mvc(ConfigurableApplicationContext context) {
        return MockMvcBuilders.webAppContextSetup((WebApplicationContext) context)
                .addFilters(context.getBean("springSecurityFilterChain", Filter.class)).build();
    }

    private static String csrf(MockMvc mvc, MockHttpSession session) throws Exception {
        var response = mvc.perform(get("/public/csrf").session(session))
                .andExpect(status().isOk()).andReturn().getResponse();
        return JsonPath.read(response.getContentAsString(), "$.token");
    }

    @Test
    void pausedExternalDatabaseCannotRecreateExpiredDemoAccounts() throws Exception {
        var database = new EmbeddedDatabaseBuilder().generateUniqueName(true).setType(EmbeddedDatabaseType.H2).build();
        try (var connection = database.getConnection()) {
            PortalSchema.migrate(database);
            var jdbc = new JdbcTemplate(database);
            var env = new MockEnvironment().withProperty("portal.jdbcUrl", connection.getMetaData().getURL())
                    .withProperty("portal.paused", "true").withProperty("portal.demoPassword", password);
            var accounts = new SessionController().demoAccounts(jdbc, new BCryptPasswordEncoder(), env,
                    new DataSourceTransactionManager(database));
            assertThrows(IllegalStateException.class, () -> accounts.run(null));
            assertEquals(0, jdbc.queryForObject("select count(*) from users", Integer.class));
            assertEquals(0, jdbc.queryForObject("select count(*) from authorities", Integer.class));
        } finally {
            database.shutdown();
        }
    }

    @Test
    void missingCsrfAndWrongPasswordLeaveSessionAnonymous() throws Exception {
        try (var context = start()) {
            var mvc = mvc(context);
            var session = new MockHttpSession();
            mvc.perform(post("/loginProcess").session(session)
                            .param("username", "editor").param("password", password))
                    .andExpect(forwardedUrl("/csrfAccessDenied"));
            mvc.perform(post("/loginProcess").session(session).param("_csrf", csrf(mvc, session))
                            .param("username", "editor").param("password", UUID.randomUUID().toString()))
                    .andExpect(redirectedUrl("/public/login.html?error"));
            mvc.perform(get("/api/me").session(session)).andExpect(status().is3xxRedirection());
        }
    }

    @Test
    void loginRotatesSessionAndOnlyFreshCsrfCanLogOut() throws Exception {
        try (var context = start()) {
            var mvc = mvc(context);
            var anonymous = new MockHttpSession();
            String oldToken = csrf(mvc, anonymous);
            String oldId = anonymous.getId();
            // 실제 로그인처럼 바로 앞 요청에서 발급된 유효한 세션 쿠키를 다시 제시한다.
            var login = mvc.perform(post("/loginProcess").session(anonymous).with(request -> {
                        request.setRequestedSessionId(oldId);
                        request.setRequestedSessionIdFromCookie(true);
                        request.setRequestedSessionIdValid(true);
                        return request;
                    }).param("_csrf", oldToken).param("username", "editor").param("password", password))
                    .andExpect(redirectedUrl("/")).andReturn();
            var session = (MockHttpSession) login.getRequest().getSession(false);
            assertFalse(oldId.equals(session.getId()));
            mvc.perform(post("/logout").session(session).param("_csrf", oldToken))
                    .andExpect(forwardedUrl("/csrfAccessDenied"));
            mvc.perform(get("/api/me").session(session)).andExpect(status().isOk())
                    .andExpect(jsonPath("$.username").value("editor"))
                    .andExpect(jsonPath("$.role").value("EDITOR"))
                    .andExpect(jsonPath("$.boot").value(SpringBootVersion.getVersion()));
            mvc.perform(get("/api/users").queryParam("page", "1").session(session))
                    .andExpect(forwardedUrl("/accessDenied"));
            mvc.perform(post("/logout").session(session).param("_csrf", csrf(mvc, session)))
                    .andExpect(redirectedUrl("/public/login.html"));
            assertTrue(session.isInvalid());
            mvc.perform(get("/api/me")).andExpect(status().is3xxRedirection());
        }
    }
}
