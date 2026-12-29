package org.egovframe.backport;

import java.security.Principal;
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;
import java.util.function.Supplier;

import org.junit.Test;
import org.springframework.security.access.AccessDeniedException;
import org.springframework.security.authentication.UsernamePasswordAuthenticationToken;
import org.springframework.security.authorization.AuthenticatedAuthorizationManager;
import org.springframework.security.authorization.AuthorityAuthorizationManager;
import org.springframework.security.concurrent.DelegatingSecurityContextRunnable;
import org.springframework.security.core.Authentication;
import org.springframework.security.core.GrantedAuthority;
import org.springframework.security.core.authority.AuthorityUtils;
import org.springframework.security.core.context.SecurityContext;
import org.springframework.security.core.context.SecurityContextHolder;
import org.springframework.security.web.authentication.preauth.PreAuthenticatedAuthenticationToken;
import org.springframework.security.web.context.SecurityContextRepository;

import static org.junit.Assert.assertEquals;
import static org.junit.Assert.assertFalse;
import static org.junit.Assert.assertNull;
import static org.junit.Assert.assertSame;
import static org.junit.Assert.assertThrows;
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
    public void preAuthenticatedReaderCanReadButNotEditDraftAndLeavesNoPrincipal() {
        Principal reader = () -> "internal-reader";
        SecurityContext context = SecurityContextHolder.createEmptyContext();
        context.setAuthentication(new PreAuthenticatedAuthenticationToken(
                reader, null, AuthorityUtils.createAuthorityList("ROLE_READER")));
        Supplier<Authentication> current = () -> SecurityContextHolder.getContext().getAuthentication();
        AuthenticatedAuthorizationManager<String> authenticated = AuthenticatedAuthorizationManager.authenticated();
        AuthorityAuthorizationManager<String> read = AuthorityAuthorizationManager.hasRole("READER");
        AuthorityAuthorizationManager<String> edit = AuthorityAuthorizationManager.hasRole("WRITER");
        String draft = "신청서 초안";

        try {
            SecurityContextHolder.clearContext();
            Runnable task = new DelegatingSecurityContextRunnable(() -> {
                assertEquals("internal-reader", current.get().getName());
                assertTrue(authenticated.check(current, draft).isGranted());
                assertTrue(read.check(current, draft).isGranted());
                edit.verify(current, draft);
            }, context);

            assertThrows(AccessDeniedException.class, task::run);
            assertNull(current.get());
            assertFalse(authenticated.check(current, draft).isGranted());
        } finally {
            SecurityContextHolder.clearContext();
        }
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

    @Test
    public void nestedWorkRestoresEachPrincipalAfterAnException() {
        SecurityContext outer = context(() -> "outer", "ROLE_WRITER");
        SecurityContext inner = context(() -> "inner", "ROLE_READER");
        IllegalStateException cancelled = new IllegalStateException("작업 취소");
        try {
            SecurityContextHolder.clearContext();
            new DelegatingSecurityContextRunnable(() -> {
                Runnable task = new DelegatingSecurityContextRunnable(() -> {
                    assertSame(inner, SecurityContextHolder.getContext());
                    throw cancelled;
                }, inner);
                assertSame(cancelled, assertThrows(IllegalStateException.class, task::run));
                assertSame(outer, SecurityContextHolder.getContext());
                assertEquals(Collections.singleton("ROLE_WRITER"), AuthorityUtils.authorityListToSet(
                        SecurityContextHolder.getContext().getAuthentication().getAuthorities()));
            }, outer).run();
            assertNull(SecurityContextHolder.getContext().getAuthentication());
        } finally {
            SecurityContextHolder.clearContext();
        }
    }

    @Test
    public void roleListEditsDoNotChangeAnExistingPrincipal() {
        List<GrantedAuthority> roles = new ArrayList<>(AuthorityUtils.createAuthorityList("ROLE_READER"));
        Principal principal = () -> "reviewer";
        Authentication original = UsernamePasswordAuthenticationToken.authenticated(principal, null, roles);
        roles.clear();
        roles.addAll(AuthorityUtils.createAuthorityList("ROLE_WRITER"));
        Authentication updated = UsernamePasswordAuthenticationToken.authenticated(principal, null, roles);

        assertEquals(Collections.singleton("ROLE_READER"), AuthorityUtils.authorityListToSet(original.getAuthorities()));
        assertEquals(Collections.singleton("ROLE_WRITER"), AuthorityUtils.authorityListToSet(updated.getAuthorities()));
        assertThrows(UnsupportedOperationException.class, () -> original.getAuthorities().clear());
    }

    private static SecurityContext context(Principal principal, String role) {
        SecurityContext context = SecurityContextHolder.createEmptyContext();
        context.setAuthentication(UsernamePasswordAuthenticationToken.authenticated(
                principal, null, AuthorityUtils.createAuthorityList(role)));
        return context;
    }
}
