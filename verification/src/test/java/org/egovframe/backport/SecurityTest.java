package org.egovframe.backport;

import java.security.Principal;
import java.util.Collections;

import org.junit.Test;
import org.springframework.security.authentication.UsernamePasswordAuthenticationToken;
import org.springframework.security.concurrent.DelegatingSecurityContextRunnable;
import org.springframework.security.core.Authentication;
import org.springframework.security.core.authority.AuthorityUtils;
import org.springframework.security.core.context.SecurityContext;
import org.springframework.security.core.context.SecurityContextHolder;
import org.springframework.security.web.context.SecurityContextRepository;

import static org.junit.Assert.assertEquals;
import static org.junit.Assert.assertNull;
import static org.junit.Assert.assertSame;
import static org.junit.Assert.assertTrue;

public class SecurityTest {
    @Test
    public void securityCoreAndWebMatchSelectedLine() {
        String line = System.getProperty("egov.line");
        String version = System.getProperty("egov.security", "");
        assertTrue("egov.line=" + line + ", egov.security=" + version,
                ("4.3.2".equals(line) && version.startsWith("5.8."))
                || ("5.1.0-Beta-2".equals(line) && version.startsWith("6.5.")));
        assertEquals("spring-security-core", version,
                SecurityContextHolder.class.getPackage().getImplementationVersion());
        assertEquals("spring-security-web", version,
                SecurityContextRepository.class.getPackage().getImplementationVersion());
    }

    @Test
    public void delegatedWorkSeesOnlyItsPrincipalAndRestoresCaller() {
        SecurityContext caller = context(() -> "caller", "ROLE_WRITER");
        Principal reader = () -> "reader";
        SecurityContext delegated = context(reader, "ROLE_READER");
        try {
            SecurityContextHolder.setContext(caller);
            new DelegatingSecurityContextRunnable(() -> {
                Authentication current = SecurityContextHolder.getContext().getAuthentication();
                assertSame(reader, current.getPrincipal());
                assertEquals("reader", current.getName());
                assertEquals(Collections.singleton("ROLE_READER"),
                        AuthorityUtils.authorityListToSet(current.getAuthorities()));
            }, delegated).run();

            assertSame(caller, SecurityContextHolder.getContext());
            assertEquals("caller", SecurityContextHolder.getContext().getAuthentication().getName());
            SecurityContextHolder.clearContext();
            assertNull(SecurityContextHolder.getContext().getAuthentication());
        } finally {
            SecurityContextHolder.clearContext();
        }
    }

    private static SecurityContext context(Principal principal, String role) {
        SecurityContext context = SecurityContextHolder.createEmptyContext();
        context.setAuthentication(UsernamePasswordAuthenticationToken.authenticated(
                principal, null, AuthorityUtils.createAuthorityList(role)));
        return context;
    }
}
