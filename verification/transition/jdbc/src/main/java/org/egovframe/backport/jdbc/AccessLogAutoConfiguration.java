package org.egovframe.backport.jdbc;

import java.util.List;
import javax.sql.DataSource;

import org.springframework.boot.autoconfigure.AutoConfiguration;
import org.springframework.boot.autoconfigure.condition.ConditionalOnBean;
import org.springframework.boot.jdbc.autoconfigure.DataSourceAutoConfiguration;
import org.springframework.context.annotation.Bean;
import org.springframework.jdbc.core.JdbcTemplate;

@AutoConfiguration(after = DataSourceAutoConfiguration.class)
@ConditionalOnBean(DataSource.class)
public class AccessLogAutoConfiguration {
    @Bean
    AccessLog accessLog(JdbcTemplate jdbc) {
        return new AccessLog(jdbc);
    }

    record AccessLog(JdbcTemplate jdbc) {
        void recordEvent(String account, String action) {
            jdbc.update("insert into access_log (account_name, event_name) values (?, ?)", account, action);
        }

        List<String> history(String account) {
            return jdbc.queryForList("select event_name from access_log where account_name = ? order by event_id",
                    String.class, account);
        }
    }
}
