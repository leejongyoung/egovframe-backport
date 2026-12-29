package org.egovframe.backport.portal;

import java.util.Arrays;
import java.util.HashMap;
import java.util.UUID;

import org.egovframe.boot.access.EgovAccessConfiguration;
import org.egovframe.boot.access.bean.AuthorityResourceMetadata;
import org.egovframe.boot.access.service.EgovAccessService;
import org.egovframe.boot.security.EgovSecurityConfiguration;
import org.egovframe.boot.security.userdetails.jdbc.EgovJdbcUserDetailsManager;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.support.BeanDefinitionOverrideException;
import org.springframework.beans.factory.support.DefaultListableBeanFactory;
import org.springframework.boot.SpringBootVersion;
import org.springframework.boot.autoconfigure.EnableAutoConfiguration;
import org.springframework.boot.autoconfigure.condition.ConditionEvaluationReport;
import org.springframework.boot.builder.SpringApplicationBuilder;
import org.springframework.boot.test.context.runner.WebApplicationContextRunner;
import org.springframework.context.ConfigurableApplicationContext;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Primary;
import org.springframework.core.env.MapPropertySource;
import org.springframework.jdbc.datasource.embedded.EmbeddedDatabase;
import org.springframework.jdbc.datasource.embedded.EmbeddedDatabaseBuilder;
import org.springframework.jdbc.datasource.embedded.EmbeddedDatabaseType;
import org.springframework.security.core.userdetails.UserDetailsService;
import org.springframework.security.crypto.bcrypt.BCryptPasswordEncoder;
import org.springframework.security.crypto.password.PasswordEncoder;
import org.springframework.security.web.SecurityFilterChain;

import static org.assertj.core.api.Assertions.assertThat;

class AutoConfigurationTest {
    // 실제 포털의 컴포넌트 스캔에 들어가지 않는 시험 전용 구성. 두 스타터 모두 imports로 발견한다.
    @EnableAutoConfiguration
    static class Controlled {
        @Bean(destroyMethod = "shutdown")
        @Primary
        EmbeddedDatabase dataSource() {
            return new EmbeddedDatabaseBuilder().generateUniqueName(true).setType(EmbeddedDatabaseType.H2)
                    .addScript("classpath:portal-security.sql").build();
        }
    }

    static class ConflictingConsumer {
        @Bean
        PasswordEncoder passwordEncoder() {
            return new BCryptPasswordEncoder();
        }
    }

    private final WebApplicationContextRunner runner = new WebApplicationContextRunner()
            .withAllowBeanDefinitionOverriding(false)
            .withUserConfiguration(Controlled.class)
            .withInitializer(context -> {
                var defaults = new HashMap<>(StarterBindings.defaults());
                // Security 스타터가 꺼진 경우에도 Boot가 기본 암호를 로그에 남기지 않게 한다.
                defaults.put("spring.security.user.password", UUID.randomUUID().toString());
                context.getEnvironment().getPropertySources().addLast(new MapPropertySource("trial", defaults));
            })
            .withPropertyValues("org.egovframe.access.global-authen=session",
                    "org.egovframe.access.sql-authority-user="
                            + "select user_id as \"userid\", authority as \"authority\" from authorities",
                    "org.egovframe.access.sql-role-and-url="
                            + "select authority as \"authority\", resource_pattern as \"url\" "
                            + "from secured_resources join secured_resources_role using(resource_id)",
                    "org.egovframe.security.jdbc-users-by-username-query="
                            + "select user_id, password, enabled from users where user_id = ?",
                    "org.egovframe.security.sql-hierarchical-roles="
                            + "select child_role as child, parent_role as parent from roles_hierarchy");

    @Test
    void missingAndCombinedModesActivateNeitherStarter() {
        for (var candidate : new WebApplicationContextRunner[] {
                runner, runner.withPropertyValues("Globals.Auth=session,security")}) {
            candidate.run(context -> {
                assertThat(context).hasNotFailed().doesNotHaveBean(EgovAccessService.class);
                assertMode(context, false, false);
            });
        }
    }

    @Test
    void sessionAloneLoadsAccessRoutes() {
        try {
            runner.withPropertyValues("Globals.Auth=session").run(context -> {
                assertThat(context).hasNotFailed().hasSingleBean(EgovAccessService.class);
                assertMode(context, true, false);
                assertFactory(context, "egovAccessService", EgovAccessConfiguration.class);
                assertThat(AuthorityResourceMetadata.getResourceMap()).isNotEmpty();
            });
        } finally {
            AuthorityResourceMetadata.setAuthorityList(null);
            AuthorityResourceMetadata.setResourceMap(null);
        }
    }

    @Test
    void securityAloneSuppliesJdbcUsersAndFilterChain() {
        runner.withPropertyValues("Globals.Auth=security").run(context -> {
            assertThat(context).hasNotFailed().doesNotHaveBean(EgovAccessService.class);
            assertMode(context, false, true);
        });
    }

    @Test
    void duplicateConsumerPasswordEncoderStopsStartup() {
        runner.withPropertyValues("Globals.Auth=security").withUserConfiguration(ConflictingConsumer.class)
                .run(context -> {
                    assertThat(context).hasFailed();
                    assertThat(context.getStartupFailure()).isInstanceOfSatisfying(BeanDefinitionOverrideException.class,
                            failure -> assertThat(failure.getBeanName()).isEqualTo("passwordEncoder"));
                });
    }

    @Test
    void runningPortalUsesSecurityAndConsumerAccessInsteadOfSessionAutoConfiguration() {
        try (var context = new SpringApplicationBuilder(PortalApplication.class)
                .properties(StarterBindings.defaults()).run("--server.port=0")) {
            assertThat(context.getEnvironment().getRequiredProperty("local.server.port", Integer.class)).isPositive();
            assertThat(context.getEnvironment().getProperty("Globals.Auth")).isEqualTo("security");
            assertMode(context, false, true);
            assertThat(context.getBeanNamesForType(EgovAccessService.class)).containsExactly("egovAccessService");
            assertFactory(context, "egovAccessService", StarterBindings.class);
        }
    }

    private static void assertMode(ConfigurableApplicationContext context, boolean access, boolean security) {
        var factory = (DefaultListableBeanFactory) context.getBeanFactory();
        assertThat(factory.isAllowBeanDefinitionOverriding()).isFalse();
        var outcomes = ConditionEvaluationReport.get(factory).getConditionAndOutcomesBySource();
        for (var type : new Class<?>[] {EgovAccessConfiguration.class, EgovSecurityConfiguration.class}) {
            boolean active = type == EgovAccessConfiguration.class ? access : security;
            assertThat(outcomes).containsKey(type.getName());
            assertThat(outcomes.get(type.getName()).isFullMatch()).as(type.getName()).isEqualTo(active);
            assertThat(context.getBeansOfType(type)).hasSize(active ? 1 : 0);
        }
        assertThat(context.getBeansOfType(AuthorityResourceMetadata.class)).hasSize(access ? 1 : 0);
        assertThat(context.getBeansOfType(EgovJdbcUserDetailsManager.class)).hasSize(security ? 1 : 0);

        // 실제 빈 정의 등록 순서다. 초기화 시각이나 필터 호출 순서가 아니다.
        var order = Arrays.stream(factory.getBeanDefinitionNames())
                .filter(name -> name.endsWith(".DataSourceAutoConfiguration")
                        || name.endsWith(".SecurityAutoConfiguration")
                        || name.equals(EgovAccessConfiguration.class.getName())
                        || name.equals(EgovSecurityConfiguration.class.getName()))
                .map(name -> name.substring(name.lastIndexOf('.') + 1)).toList();
        if (access) {
            assertThat(order).containsSubsequence("DataSourceAutoConfiguration", "EgovAccessConfiguration");
        }
        if (security) {
            assertThat(order).containsSubsequence("DataSourceAutoConfiguration", "EgovSecurityConfiguration",
                    "SecurityAutoConfiguration");
            assertThat(context.getBeanNamesForType(UserDetailsService.class)).containsExactly("jdbcUserService");
            assertThat(context.getBeanNamesForType(SecurityFilterChain.class)).containsExactly("securityFilterChain");
            assertFactory(context, "securityFilterChain", EgovSecurityConfiguration.class);
            assertThat(outcomes.entrySet()).anyMatch(entry -> entry.getKey().endsWith(".UserDetailsServiceAutoConfiguration")
                    && !entry.getValue().isFullMatch());
        }
        System.out.printf("Boot=%s Globals.Auth=%s Access=%s Security=%s override=%s order=%s chains=%s%n",
                SpringBootVersion.getVersion(), context.getEnvironment().getProperty("Globals.Auth"), access, security,
                factory.isAllowBeanDefinitionOverriding(), order, context.getBeansOfType(SecurityFilterChain.class).keySet());
    }

    private static void assertFactory(ConfigurableApplicationContext context, String bean, Class<?> owner) {
        String factory = context.getBeanFactory().getBeanDefinition(bean).getFactoryBeanName();
        assertThat(context.getBean(factory)).isInstanceOf(owner);
    }
}
