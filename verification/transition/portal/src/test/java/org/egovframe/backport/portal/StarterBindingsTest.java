package org.egovframe.backport.portal;

import java.util.Map;
import java.util.UUID;

import org.egovframe.boot.access.service.EgovAccessService;
import org.egovframe.boot.crypto.service.EgovEnvCryptoService;
import org.egovframe.boot.logging.filter.EgovTraceLoggingFilter;
import org.egovframe.boot.security.userdetails.EgovUserDetails;
import org.junit.jupiter.api.Test;
import org.slf4j.MDC;
import org.springframework.boot.builder.SpringApplicationBuilder;
import org.springframework.boot.web.servlet.FilterRegistrationBean;
import org.springframework.mock.web.MockHttpServletRequest;
import org.springframework.mock.web.MockHttpServletResponse;
import org.springframework.security.authentication.AuthenticationManager;
import org.springframework.security.authentication.UsernamePasswordAuthenticationToken;
import org.springframework.security.core.GrantedAuthority;

import static org.assertj.core.api.Assertions.assertThat;
import static org.junit.jupiter.api.Assertions.assertInstanceOf;

class StarterBindingsTest {
    @Test
    void securityAndAccessShareRolesAlongsideTracingAndUtf8Crypto() throws Exception {
        String password = UUID.randomUUID().toString();
        try (var context = new SpringApplicationBuilder(PortalApplication.class)
                .properties(StarterBindings.defaults()).run("--server.port=0", "--portal.demoPassword=" + password)) {
            var editor = context.getBean(AuthenticationManager.class).authenticate(
                    UsernamePasswordAuthenticationToken.unauthenticated("editor", password));
            assertInstanceOf(EgovUserDetails.class, editor.getPrincipal());
            assertThat(editor.getAuthorities()).extracting(GrantedAuthority::getAuthority)
                    .contains("ROLE_EDITOR").doesNotContain("ROLE_APPROVER");

            var access = context.getBean(EgovAccessService.class);
            assertThat(access.getAuthorityUser())
                    .contains(Map.of("userid", editor.getName(), "authority", "ROLE_EDITOR"))
                    .doesNotContain(Map.of("userid", editor.getName(), "authority", "ROLE_APPROVER"));
            var routes = access.getRoleAndUrl();
            assertThat(routes).filteredOn(row -> "/api/apply".matches((String) row.get("url")))
                    .extracting(row -> row.get("authority")).containsOnly("ROLE_EDITOR");
            assertThat(routes).filteredOn(row -> "/api/approve".matches((String) row.get("url")))
                    .extracting(row -> row.get("authority")).containsOnly("ROLE_APPROVER");

            var crypto = context.getBean(EgovEnvCryptoService.class);
            assertThat(crypto.isCrypto()).isTrue();
            String title = "서울 + 부산 / 업무 신청 27%";
            String encoded = crypto.encrypt(title);
            assertThat(encoded).isNotBlank().isNotEqualTo(title);
            assertThat(crypto.decrypt(encoded)).isEqualTo(title);

            var registration = context.getBean("egovTraceLoggingFilter", FilterRegistrationBean.class);
            var trace = assertInstanceOf(EgovTraceLoggingFilter.class, registration.getFilter());
            trace.doFilter(new MockHttpServletRequest("GET", "/api/menu"), new MockHttpServletResponse(),
                    (request, response) -> assertThat(MDC.get("portalTrace")).isNotBlank());
            assertThat(MDC.get("portalTrace")).isNull();
        }
    }
}
