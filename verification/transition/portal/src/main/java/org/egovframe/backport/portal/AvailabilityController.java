package org.egovframe.backport.portal;

import java.io.IOException;
import java.util.Map;

import jakarta.servlet.FilterChain;
import jakarta.servlet.ServletException;
import jakarta.servlet.http.HttpFilter;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import org.springframework.boot.web.servlet.FilterRegistrationBean;
import org.springframework.context.annotation.Bean;
import org.springframework.http.MediaType;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class AvailabilityController {
    private final WriteWindow window;

    public AvailabilityController(WriteWindow window) {
        this.window = window;
    }

    @GetMapping("/api/availability")
    Map<String, Boolean> availability() {
        return Map.of("paused", window.paused());
    }

    // 전환 중에는 기본 순서로 Security의 인증·권한·CSRF 검사 뒤, MVC의 multipart 처리 전에 차단한다.
    @Bean
    FilterRegistrationBean<HttpFilter> portalWriteInterceptor() {
        var registration = new FilterRegistrationBean<HttpFilter>(new WriteInterceptor());
        registration.addUrlPatterns("/api/*");
        registration.setEnabled(window.paused());
        return registration;
    }

    private static final class WriteInterceptor extends HttpFilter {
        @Override
        protected void doFilter(HttpServletRequest request, HttpServletResponse response, FilterChain chain)
                throws IOException, ServletException {
            switch (request.getMethod()) {
                case "GET", "HEAD", "OPTIONS" -> chain.doFilter(request, response);
                default -> {
                    response.setStatus(HttpServletResponse.SC_SERVICE_UNAVAILABLE);
                    response.setContentType(MediaType.APPLICATION_JSON_VALUE);
                    response.getOutputStream().print("{\"paused\":true}");
                }
            }
        }
    }
}