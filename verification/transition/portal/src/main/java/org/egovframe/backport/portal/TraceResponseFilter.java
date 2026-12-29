package org.egovframe.backport.portal;

import java.io.IOException;

import jakarta.servlet.FilterChain;
import jakarta.servlet.ServletException;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import org.egovframe.boot.logging.EgovLoggingProperties;
import org.slf4j.MDC;
import org.springframework.core.Ordered;
import org.springframework.core.annotation.Order;
import org.springframework.stereotype.Component;
import org.springframework.web.filter.OncePerRequestFilter;

/** 스타터가 만든 추적 ID만 응답에 싣는다. ID 생성·접근 로그·MDC 정리는 스타터가 담당한다. */
@Component
@Order(Ordered.HIGHEST_PRECEDENCE + 2)
class TraceResponseFilter extends OncePerRequestFilter {
    private final String traceKey;

    TraceResponseFilter(EgovLoggingProperties logging) {
        traceKey = logging.getTrace().getTraceIdKey();
    }

    @Override
    protected void doFilterInternal(HttpServletRequest request, HttpServletResponse response, FilterChain chain)
            throws ServletException, IOException {
        String traceId = MDC.get(traceKey);
        if (traceId != null) {
            response.setHeader("X-Trace-Id", traceId);
        }
        chain.doFilter(request, response);
    }
}
