package org.egovframe.backport.portal;

import com.zaxxer.hikari.HikariDataSource;
import egovframework.com.sym.ccm.cde.entity.CmmnDetailCode;
import egovframework.com.sym.ccm.cde.repository.EgovCmmnDetailCodeManageRepository;
import egovframework.com.sym.ccm.cde.service.impl.EgovCmmnDetailCodeLookupServiceImpl;
import org.egovframe.rte.fdl.cmmn.trace.LeaveaTrace;
import org.springframework.boot.autoconfigure.domain.EntityScan;
import org.springframework.boot.builder.SpringApplicationBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.context.annotation.Import;
import org.springframework.context.annotation.Primary;
import org.springframework.context.annotation.Profile;
import org.springframework.core.env.Environment;
import org.springframework.core.io.ClassPathResource;
import org.springframework.data.jpa.repository.config.EnableJpaRepositories;
import org.springframework.jdbc.datasource.init.ResourceDatabasePopulator;

@Configuration(proxyBeanMethods = false)
@Profile("managed")
@EntityScan(basePackageClasses = CmmnDetailCode.class)
@EnableJpaRepositories(basePackageClasses = EgovCmmnDetailCodeManageRepository.class)
@Import(EgovCmmnDetailCodeLookupServiceImpl.class)
public class ManagedPortal {
    public static void main(String[] args) {
        application().run(args);
    }

    static SpringApplicationBuilder application() {
        return new SpringApplicationBuilder(PortalApplication.class)
                .profiles("managed").properties(StarterBindings.defaults());
    }

    @Bean
    LeaveaTrace leaveaTrace() {
        return new LeaveaTrace();
    }

    @Bean
    @Primary
    HikariDataSource dataSource(Environment environment) {
        var source = new HikariDataSource();
        source.setJdbcUrl(environment.getRequiredProperty("portal.jdbcUrl"));
        source.setUsername("sa");
        try {
            if (WriteWindow.paused(environment)) {
                PortalSchema.verifyCurrent(source);
            } else {
                PortalSchema.migrate(source);
                var codes = new ResourceDatabasePopulator(new ClassPathResource("codes.sql"));
                codes.setSqlScriptEncoding("UTF-8");
                codes.execute(source);
            }
            return source;
        } catch (RuntimeException failure) {
            source.close();
            throw failure;
        }
    }
}
