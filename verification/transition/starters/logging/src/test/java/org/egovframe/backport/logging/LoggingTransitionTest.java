package org.egovframe.backport.logging;

import ch.qos.logback.classic.Logger;
import ch.qos.logback.classic.spi.ILoggingEvent;
import ch.qos.logback.core.read.ListAppender;
import jakarta.servlet.Filter;
import jakarta.servlet.ServletException;
import jakarta.servlet.http.HttpServlet;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import org.junit.jupiter.api.Test;
import org.slf4j.LoggerFactory;
import org.slf4j.MDC;
import org.springframework.boot.SpringApplication;
import org.springframework.boot.SpringBootConfiguration;
import org.springframework.boot.WebApplicationType;
import org.springframework.boot.autoconfigure.EnableAutoConfiguration;
import org.springframework.boot.web.servlet.FilterRegistrationBean;
import org.springframework.mock.web.MockFilterChain;
import org.springframework.mock.web.MockHttpServletRequest;
import org.springframework.mock.web.MockHttpServletResponse;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

class LoggingTransitionTest {
    @SpringBootConfiguration(proxyBeanMethods = false)
    @EnableAutoConfiguration
    static class Application {}

    @Test
    void failedRequestKeepsItsTraceInTheAccessLogButNotOnTheThread() {
        var app = new SpringApplication(Application.class);
        app.setWebApplicationType(WebApplicationType.NONE);
        app.setRegisterShutdownHook(false);
        try (var context = app.run("--org.egovframe.logging.trace.enabled=true",
                "--org.egovframe.logging.trace.trace-id-key=trialTrace",
                "--org.egovframe.logging.trace.span-id-key=trialSpan")) {
            assertThat(context.getEnvironment().getProperty("logging.pattern.correlation"))
                    .isEqualTo("[%X{trialTrace:-},%X{trialSpan:-}] ");
            var filters = context.getBeanProvider(FilterRegistrationBean.class).orderedStream()
                    .map(FilterRegistrationBean::getFilter).toArray(Filter[]::new);
            var failure = new ServletException("service unavailable");
            var chain = new MockFilterChain(new HttpServlet() {
                @Override
                protected void service(HttpServletRequest request, HttpServletResponse response) throws ServletException {
                    request.setAttribute("requestTrace", MDC.get("trialTrace"));
                    response.setStatus(503);
                    throw failure;
                }
            }, filters);
            var request = new MockHttpServletRequest("GET", "/reports");
            var logger = (Logger) LoggerFactory.getLogger("org.egovframe.boot.logging.access");
            var events = new ListAppender<ILoggingEvent>() {
                @Override
                protected void append(ILoggingEvent event) {
                    event.prepareForDeferredProcessing();
                    super.append(event);
                }
            };
            events.start();
            logger.addAppender(events);
            try {
                assertThatThrownBy(() -> chain.doFilter(request, new MockHttpServletResponse())).isSameAs(failure);
                assertThat(events.list).singleElement().satisfies(event -> {
                    assertThat(event.getFormattedMessage()).startsWith("GET /reports - status=503 ");
                    assertThat(event.getMDCPropertyMap().get("trialTrace")).isNotBlank()
                            .isEqualTo(request.getAttribute("requestTrace"));
                });
                assertThat(MDC.get("trialTrace")).isNull();
            } finally {
                logger.detachAppender(events);
                events.stop();
                MDC.remove("trialTrace");
            }
        }
    }
}
