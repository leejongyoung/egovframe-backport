package org.egovframe.backport.portal;

import java.time.Clock;
import java.time.ZoneId;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.scheduling.annotation.EnableScheduling;

@Configuration(proxyBeanMethods = false)
@EnableScheduling
class WorkSummarySchedule {
    static final String ZONE = "Asia/Seoul";

    @Bean
    Clock summaryClock() {
        return Clock.system(ZoneId.of(ZONE));
    }
}
