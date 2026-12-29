package org.egovframe.backport.portal;

import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.boot.builder.SpringApplicationBuilder;
import org.springframework.boot.web.servlet.support.SpringBootServletInitializer;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Primary;
import org.springframework.jdbc.datasource.embedded.EmbeddedDatabase;
import org.springframework.jdbc.datasource.embedded.EmbeddedDatabaseBuilder;
import org.springframework.jdbc.datasource.embedded.EmbeddedDatabaseType;

@SpringBootApplication
public class PortalApplication extends SpringBootServletInitializer {
    @Override
    protected SpringApplicationBuilder configure(SpringApplicationBuilder builder) {
        return builder.sources(PortalApplication.class).properties(StarterBindings.defaults());
    }

    public static void main(String[] args) {
        new PortalApplication().configure(new SpringApplicationBuilder())
                .initializers(context -> {
                    if (!"127.0.0.1".equals(context.getEnvironment().getProperty("server.address"))) {
                        throw new IllegalStateException("샘플 포털은 127.0.0.1에서만 실행할 수 있습니다.");
                    }
                }).run(args);
    }

    @Bean(destroyMethod = "shutdown")
    @Primary
    EmbeddedDatabase dataSource() {
        return new EmbeddedDatabaseBuilder().generateUniqueName(true).setType(EmbeddedDatabaseType.H2)
                .setScriptEncoding("UTF-8")
                .addScript("classpath:portal-security.sql")
                .addScript("classpath:portal-work.sql")
                .build();
    }
}
