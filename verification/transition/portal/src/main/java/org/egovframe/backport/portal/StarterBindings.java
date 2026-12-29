package org.egovframe.backport.portal;

import java.util.Map;
import java.util.UUID;

import javax.sql.DataSource;

import org.egovframe.boot.access.service.impl.EgovAccessDao;
import org.egovframe.boot.access.service.impl.EgovAccessServiceImpl;
import org.egovframe.boot.crypto.EgovPasswordEncoder;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.boot.autoconfigure.condition.ConditionalOnProperty;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

// Security가 인증을 담당한다. Access의 session 인터셉터 대신 같은 DB의 조회 서비스만 사용한다.
@Configuration(proxyBeanMethods = false)
@ConditionalOnProperty(prefix = "Globals", name = "Auth", havingValue = "security")
public class StarterBindings {
    // Linux MySQL과 MariaDB는 테이블 이름 대소문자를 구분한다. 두 스타터가 같은 DDL을 읽는다.
    private static final String ROLES_AND_URL = """
            select r.resource_pattern as "url", rr.authority as "authority"
            from secured_resources r join secured_resources_role rr on rr.resource_id = r.resource_id
            where r.resource_type = 'url' order by r.sort_order
            """;

    /** 내장 서버와 외부 WAR가 각각 기동할 때만 쓰는 합성 키다. 저장 자료 복구에는 쓰지 않는다. */
    public static Map<String, Object> defaults() {
        String key = UUID.randomUUID().toString();
        String algorithm = "SHA-256";
        var encoder = new EgovPasswordEncoder();
        encoder.setAlgorithm(algorithm);
        return Map.of(
                "org.egovframe.crypto.crypto", true,
                "org.egovframe.crypto.algorithm", algorithm,
                "org.egovframe.crypto.algorithm-key", key,
                "org.egovframe.crypto.algorithm-key-hash", encoder.encryptPassword(key),
                "org.egovframe.crypto.crypto-block-size", 2048,
                "org.egovframe.security.sql-roles-and-url", ROLES_AND_URL,
                "Globals.DbType", "Trial");
    }

    @Bean
    EgovAccessDao egovAccessDao(@Qualifier("dataSource") DataSource dataSource) {
        var dao = new EgovAccessDao();
        dao.setDataSource(dataSource);
        dao.setAuthorityUserQuery("""
                select user_id as "userid", authority as "authority" from authorities
                """);
        dao.setRoleAndUrlQuery(ROLES_AND_URL);
        return dao;
    }

    @Bean
    EgovAccessServiceImpl egovAccessService(EgovAccessDao dao) {
        var service = new EgovAccessServiceImpl();
        service.setEgovAccessDao(dao);
        return service;
    }
}
