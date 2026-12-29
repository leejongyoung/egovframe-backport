package org.egovframe.backport.portal;

import java.net.CookieManager;
import java.net.URI;
import java.net.URLEncoder;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;
import java.util.concurrent.LinkedBlockingQueue;
import java.util.concurrent.TimeUnit;

import ch.qos.logback.classic.Logger;
import ch.qos.logback.classic.spi.ILoggingEvent;
import ch.qos.logback.core.AppenderBase;
import com.jayway.jsonpath.JsonPath;
import jakarta.servlet.ServletException;
import jakarta.servlet.ServletRequestEvent;
import jakarta.servlet.ServletRequestListener;
import jakarta.servlet.http.HttpServlet;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import org.junit.jupiter.api.AfterAll;
import org.junit.jupiter.api.BeforeAll;
import org.junit.jupiter.api.Test;
import org.slf4j.LoggerFactory;
import org.slf4j.MDC;
import org.springframework.boot.builder.SpringApplicationBuilder;
import org.springframework.boot.web.servlet.FilterRegistrationBean;
import org.springframework.context.ConfigurableApplicationContext;
import org.springframework.mock.web.MockFilterChain;
import org.springframework.mock.web.MockHttpServletRequest;
import org.springframework.mock.web.MockHttpServletResponse;

import static java.nio.charset.StandardCharsets.UTF_8;
import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

class TraceResponseTest {
    private static ConfigurableApplicationContext app;

    // HTTP 클라이언트 스레드가 아니라 서블릿 필터 체인에서 돌아온 서버 스레드를 확인한다.
    static class Completions implements ServletRequestListener {
        final LinkedBlockingQueue<Boolean> cleared = new LinkedBlockingQueue<>();

        @Override
        public void requestDestroyed(ServletRequestEvent event) {
            cleared.add(MDC.get("portalTrace") == null && MDC.get("portalSpan") == null);
        }
    }

    @BeforeAll
    static void startPortal() {
        app = new SpringApplicationBuilder(PortalApplication.class, Completions.class)
                .properties(StarterBindings.defaults()).run("--server.port=0");
    }

    @AfterAll
    static void stopPortal() {
        app.close();
    }

    @Test
    void successfulAndMethodNotAllowedResponsesMatchSeparateAccessLogs() throws Exception {
        URI uri = URI.create("http://127.0.0.1:" + app.getEnvironment().getRequiredProperty("local.server.port")
                + "/public/csrf?note=query-marker");
        var client = HttpClient.newBuilder().proxy(HttpClient.Builder.NO_PROXY)
                .cookieHandler(new CookieManager()).connectTimeout(Duration.ofSeconds(10)).build();
        try (var log = new AccessLog()) {
            var request = HttpRequest.newBuilder(uri).timeout(Duration.ofSeconds(10))
                    .header("X-Trace-Id", "client-marker");
            var normal = client.send(request.GET().build(), HttpResponse.BodyHandlers.ofString(UTF_8));
            String first = checkResponse(log, normal, 200);

            // 유효한 CSRF 토큰으로 보안 필터를 통과해야 MVC의 메서드 예외가 발생한다.
            String token = JsonPath.read(normal.body(), "$.token");
            var post = request.header("Content-Type", "application/x-www-form-urlencoded")
                    .POST(HttpRequest.BodyPublishers.ofString("_csrf=" + URLEncoder.encode(token, UTF_8)
                            + "&title=body-marker")).build();
            var failure = client.send(post, HttpResponse.BodyHandlers.ofString(UTF_8));
            assertThat(checkResponse(log, failure, 405)).isNotEqualTo(first);
            assertThat((Integer) JsonPath.read(failure.body(), "$.status")).isEqualTo(405);
        }
    }

    private String checkResponse(AccessLog log, HttpResponse<?> response, int status) throws InterruptedException {
        assertThat(response.statusCode()).isEqualTo(status);
        assertThat(app.getBean(Completions.class).cleared.poll(10, TimeUnit.SECONDS)).isTrue();
        String id = log.take(response.request().method() + " /public/csrf", status);
        assertThat(response.headers().allValues("X-Trace-Id")).containsExactly(id);
        return id;
    }

    @Test
    void escapingServletFailurePreservesExceptionAndClearsBothKeys() {
        var failure = new ServletException("test-only failure");
        // 실제 포털의 필터를 사용하되 예외를 던지는 서블릿은 서버에 등록하지 않는다.
        var chain = new MockFilterChain(new HttpServlet() {
            @Override
            protected void service(HttpServletRequest request, HttpServletResponse response) throws ServletException {
                MDC.put("portalSpan", "test-span");
                response.setStatus(503);
                throw failure;
            }
        }, app.getBean("egovTraceLoggingFilter", FilterRegistrationBean.class).getFilter(),
                app.getBean("egovRequestLoggingFilter", FilterRegistrationBean.class).getFilter(),
                app.getBean(TraceResponseFilter.class));
        var response = new MockHttpServletResponse();
        try (var log = new AccessLog()) {
            assertThatThrownBy(() -> chain.doFilter(new MockHttpServletRequest("GET", "/api/menu"), response))
                    .isSameAs(failure);
            assertThat(response.getHeader("X-Trace-Id")).isEqualTo(log.take("GET /api/menu", 503));
            assertThat(MDC.get("portalTrace")).isNull();
            assertThat(MDC.get("portalSpan")).isNull();
        } finally {
            MDC.remove("portalTrace");
            MDC.remove("portalSpan");
        }
    }

    private static class AccessLog extends AppenderBase<ILoggingEvent> implements AutoCloseable {
        private final Logger logger = (Logger) LoggerFactory.getLogger("org.egovframe.boot.logging.access");
        private final LinkedBlockingQueue<ILoggingEvent> events = new LinkedBlockingQueue<>();

        AccessLog() {
            start();
            logger.addAppender(this);
        }

        @Override
        protected void append(ILoggingEvent event) {
            event.prepareForDeferredProcessing();
            events.add(event);
        }

        String take(String route, int status) {
            assertThat(events.size()).isOne();
            var event = events.remove();
            // 쿼리, 헤더, 폼, 예외 내용은 실패 메시지에도 출력하지 않는다.
            assertThat(event.getFormattedMessage().matches(route + " - status=" + status + " time=\\d+ms")).isTrue();
            assertThat(event.getThrowableProxy()).isNull();
            String trace = event.getMDCPropertyMap().get("portalTrace");
            assertThat(trace).isNotBlank().isNotEqualTo("client-marker");
            return trace;
        }

        @Override
        public void close() {
            logger.detachAppender(this);
            stop();
        }
    }
}
