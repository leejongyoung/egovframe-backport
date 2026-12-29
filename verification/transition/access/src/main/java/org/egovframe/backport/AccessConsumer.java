package org.egovframe.backport;

import java.io.File;
import java.util.Collection;
import java.util.Collections;
import java.util.LinkedHashMap;

import org.springframework.security.access.AccessDecisionManager;
import org.springframework.security.access.ConfigAttribute;
import org.springframework.security.access.SecurityConfig;
import org.springframework.security.core.Authentication;
import org.springframework.security.web.FilterInvocation;
import org.springframework.security.web.access.intercept.DefaultFilterInvocationSecurityMetadataSource;
import org.springframework.security.web.access.intercept.FilterInvocationSecurityMetadataSource;
import org.springframework.security.web.access.intercept.FilterSecurityInterceptor;
import org.springframework.security.web.util.matcher.AnyRequestMatcher;
import org.springframework.security.web.util.matcher.RequestMatcher;

public final class AccessConsumer {
    static final Class<?>[] FROM_CORE = {ConfigAttribute.class, SecurityConfig.class, AccessDecisionManager.class};
    static final Class<?>[] FROM_WEB = {FilterInvocationSecurityMetadataSource.class,
            DefaultFilterInvocationSecurityMetadataSource.class, FilterSecurityInterceptor.class};

    private static void origin(String version, String module, Class<?>... types) throws Exception {
        String expected = "spring-security-" + module + "-" + version + ".jar";
        for (Class<?> type : types) {
            String resource = type.getName().replace('.', '/') + ".class";
            String jar = new File(type.getProtectionDomain().getCodeSource().getLocation().toURI()).getName();
            System.out.println(type.getName() + " -> " + jar);
            if (!expected.equals(jar) || Collections.list(type.getClassLoader().getResources(resource)).size() != 1) {
                throw new AssertionError(type.getName() + ": expected only " + expected);
            }
        }
    }

    static void verifyOrigins(String version, boolean split) throws Exception {
        origin(version, "core", Authentication.class);
        origin(version, "web", FilterInvocation.class, RequestMatcher.class);
        origin(version, split ? "access" : "core", FROM_CORE);
        origin(version, split ? "access" : "web", FROM_WEB);
    }

    static void verifyMetadata() {
        LinkedHashMap<RequestMatcher, Collection<ConfigAttribute>> rules = new LinkedHashMap<>();
        rules.put(AnyRequestMatcher.INSTANCE, SecurityConfig.createList("ROLE_READER", "ROLE_EDITOR"));
        FilterInvocationSecurityMetadataSource source = new DefaultFilterInvocationSecurityMetadataSource(rules);
        FilterSecurityInterceptor interceptor = new FilterSecurityInterceptor();
        interceptor.setSecurityMetadataSource(source);
        if (interceptor.getSecurityMetadataSource() != source || interceptor.getSecureObjectClass() != FilterInvocation.class
                || !source.supports(FilterInvocation.class)) {
            throw new AssertionError("FilterInvocation metadata binding");
        }
        Collection<ConfigAttribute> attributes = source.getAllConfigAttributes();
        if (attributes.size() != 2 || !attributes.contains(new SecurityConfig("ROLE_READER"))
                || !attributes.contains(new SecurityConfig("ROLE_EDITOR"))) {
            throw new AssertionError(attributes);
        }
        System.out.println("FilterInvocation metadata: " + attributes);
    }

    public static void main(String[] args) throws Exception {
        verifyOrigins(args[0], false);
        verifyMetadata();
    }
}
