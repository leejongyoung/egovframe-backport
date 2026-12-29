package org.egovframe.backport.rollback;

import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

import org.egovframe.boot.logging.EgovLoggingConfiguration;
import org.egovframe.boot.logging.EgovLoggingProperties;
import org.egovframe.boot.logging.filter.EgovRequestLoggingFilter;
import org.egovframe.boot.logging.filter.EgovTraceLoggingFilter;
import org.springframework.boot.SpringApplication;
import org.springframework.boot.SpringBootConfiguration;
import org.springframework.boot.SpringBootVersion;
import org.springframework.boot.WebApplicationType;
import org.springframework.boot.autoconfigure.EnableAutoConfiguration;
import org.springframework.boot.web.servlet.FilterRegistrationBean;
import org.springframework.core.Ordered;

/** 두 스타터에 같은 소비자 바이트코드를 사용하고 자동설정과 환경 후처리기 등록을 그대로 거친다. */
@SpringBootConfiguration(proxyBeanMethods = false)
@EnableAutoConfiguration
public class LoggingProbe {
    public static void main(String[] args) throws Exception {
        var app = new SpringApplication(LoggingProbe.class);
        app.setWebApplicationType(WebApplicationType.NONE);
        app.setRegisterShutdownHook(false);
        try (var context = app.run("--spring.config.location=file:./logging.properties")) {
            var jar = Path.of("trial-logging-1.jar");
            checkOrigin(SpringApplication.class, Path.of(args[0]));
            checkOrigin(context.getBean(EgovLoggingConfiguration.class).getClass(), jar);
            var properties = context.getBean(EgovLoggingProperties.class);
            checkOrigin(properties.getClass(), jar);
            var trace = context.getBean("egovTraceLoggingFilter", FilterRegistrationBean.class);
            checkOrigin(EgovTraceLoggingFilter.class.cast(trace.getFilter()).getClass(), jar);
            if (!properties.isEnabled() || !properties.getTrace().isEnabled() || !trace.isEnabled()
                    || trace.getOrder() != Ordered.HIGHEST_PRECEDENCE) {
                throw new IllegalStateException("추적 필터 설정 또는 순서 불일치");
            }
            boolean request = context.containsBean("egovRequestLoggingFilter");
            if (request != properties.getRequest().isEnabled()) {
                throw new IllegalStateException("요청 필터 설정과 실제 등록 불일치");
            }
            if (request) {
                var filter = context.getBean("egovRequestLoggingFilter", FilterRegistrationBean.class);
                checkOrigin(EgovRequestLoggingFilter.class.cast(filter.getFilter()).getClass(), jar);
                if (!filter.isEnabled() || filter.getOrder() != trace.getOrder() + 1) {
                    throw new IllegalStateException("요청 필터 상태 또는 순서 불일치");
                }
            }
            var settings = properties.getTrace();
            String observed = String.join("\t", System.getProperty("java.specification.version"),
                    SpringBootVersion.getVersion(), Boolean.toString(request), settings.getTraceIdKey(),
                    settings.getSpanIdKey(), context.getEnvironment().getRequiredProperty("logging.pattern.correlation"));
            Files.writeString(Path.of(args[1]), observed, StandardOpenOption.CREATE_NEW);
        }
    }

    private static void checkOrigin(Class<?> type, Path expected) throws Exception {
        var source = type.getProtectionDomain().getCodeSource();
        if (!Files.isSameFile(expected, Path.of(source.getLocation().toURI()))) {
            throw new IllegalStateException("다른 JAR에서 읽은 클래스: " + type.getName());
        }
    }
}
