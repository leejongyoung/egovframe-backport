package org.egovframe.backport.portal;

import javax.sql.DataSource;

import jakarta.annotation.PreDestroy;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.boot.builder.SpringApplicationBuilder;
import org.springframework.boot.web.servlet.support.SpringBootServletInitializer;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Primary;
import org.springframework.core.env.Environment;
import org.springframework.jdbc.datasource.DriverManagerDataSource;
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

    private EmbeddedDatabase embedded;

    @Bean
    @Primary
    DataSource dataSource(Environment environment) throws Exception {
        String url = environment.getProperty("portal.jdbcUrl");
        DataSource source;
        if (url == null) {
            embedded = new EmbeddedDatabaseBuilder().generateUniqueName(true).setType(EmbeddedDatabaseType.H2)
                    .build();
            source = embedded;
        } else {
            if (!url.matches("jdbc:(postgresql|mysql|mariadb)://127\\.0\\.0\\.1:[0-9]+/(portal|restored)(\\?.*)?")
                    && !url.matches("jdbc:h2:mem:[a-z0-9-]+;DB_CLOSE_DELAY=-1")) {
                throw new IllegalArgumentException("격리된 로컬 시험 DB만 사용할 수 있습니다.");
            }
            var database = new DriverManagerDataSource(url, environment.getRequiredProperty("portal.user"),
                    environment.getRequiredProperty("portal.password"));
            // 외부 Tomcat의 부모 클래스 로더에서는 WAR 내부의 JDBC 공급자를 볼 수 없다.
            database.setDriverClassName(switch (url.split(":", 3)[1]) {
                case "postgresql" -> "org.postgresql.Driver";
                case "mysql" -> "com.mysql.cj.jdbc.Driver";
                case "mariadb" -> "org.mariadb.jdbc.Driver";
                case "h2" -> "org.h2.Driver";
                default -> throw new IllegalArgumentException("지원하지 않는 JDBC 드라이버입니다.");
            });
            source = database;
        }
        // 새 H2는 합성 데이터가 필요하다. 중지 중인 외부 DB에는 이행 DDL도 실행하지 않는다.
        if (embedded == null && WriteWindow.paused(environment)) {
            PortalSchema.verifyCurrent(source);
        } else {
            PortalSchema.migrate(source);
        }
        return source;
    }

    @PreDestroy
    void closeEmbedded() {
        if (embedded != null) {
            embedded.shutdown();
        }
    }
}
