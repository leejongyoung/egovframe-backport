package org.egovframe.backport.portal;

import java.util.Map;
import java.util.UUID;

import org.springframework.boot.ApplicationRunner;
import org.springframework.boot.SpringBootVersion;
import org.springframework.context.annotation.Bean;
import org.springframework.core.env.Environment;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.security.access.AccessDeniedException;
import org.springframework.security.core.Authentication;
import org.springframework.security.core.GrantedAuthority;
import org.springframework.security.crypto.password.PasswordEncoder;
import org.springframework.security.web.csrf.CsrfToken;
import org.springframework.transaction.PlatformTransactionManager;
import org.springframework.transaction.support.TransactionTemplate;
import org.springframework.util.StringUtils;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class SessionController {
    private static final Map<String, String> ACCOUNTS = Map.of(
            "editor", "ROLE_EDITOR", "approver", "ROLE_APPROVER");

    // 복귀·재기동 때 철회된 권한이나 기존 비밀번호를 초기화하지 않는다.
    @Bean
    ApplicationRunner demoAccounts(JdbcTemplate jdbc, PasswordEncoder encoder, Environment environment,
                                   PlatformTransactionManager transactions) {
        return args -> new TransactionTemplate(transactions).executeWithoutResult(status -> {
            if (!jdbc.queryForList("select user_id from users limit 1", String.class).isEmpty()) {
                return;
            }
            if (environment.containsProperty("portal.jdbcUrl") && WriteWindow.paused(environment)) {
                throw new IllegalStateException("조회 전용 DB에서 시험 계정을 새로 만들 수 없습니다.");
            }
            String configured = environment.getProperty("portal.demoPassword");
            if (!StringUtils.hasText(configured) && environment.containsProperty("portal.jdbcUrl")) {
                throw new IllegalStateException("영속 시험 DB를 만들 때 시험 비밀번호가 필요합니다.");
            }
            String password = StringUtils.hasText(configured) ? configured : UUID.randomUUID().toString();
            ACCOUNTS.forEach((username, authority) -> {
                jdbc.update("insert into users (user_id, password, enabled) values (?, ?, true)",
                        username, encoder.encode(password));
                jdbc.update("insert into authorities (user_id, authority) values (?, ?)", username, authority);
            });
        });
    }

    @GetMapping("/public/csrf")
    Map<String, String> csrf(CsrfToken token) {
        return Map.of("token", token.getToken());
    }

    @GetMapping("/api/me")
    Map<String, String> me(Authentication authentication) {
        String authority = authentication.getAuthorities().stream().map(GrantedAuthority::getAuthority)
                .filter(ACCOUNTS::containsValue).findFirst()
                .orElseThrow(() -> new AccessDeniedException("포털 역할이 없습니다."));
        return Map.of("username", authentication.getName(), "role", authority.substring("ROLE_".length()),
                "boot", SpringBootVersion.getVersion());
    }

    // 스타터가 접근 거부 시 원래 HTTP 메서드로 전달하므로 GET과 POST 모두 여기서 응답을 끝낸다.
    @RequestMapping({"/accessDenied", "/csrfAccessDenied"})
    ResponseEntity<Void> denied() {
        return ResponseEntity.status(HttpStatus.FORBIDDEN).build();
    }
}
