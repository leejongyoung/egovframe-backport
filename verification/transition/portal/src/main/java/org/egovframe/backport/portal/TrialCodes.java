package org.egovframe.backport.portal;

import java.util.Map;

import org.springframework.context.annotation.Profile;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

// 두 WAR의 기존 스키마와 비교 조건을 유지합니다.
@RestController
@Profile("!managed")
class TrialCodes {
    @GetMapping("/api/codes")
    Map<String, Object> codes() {
        return Map.of("editable", false, "names", Map.of("PENDING", "승인 대기", "APPROVED", "승인 완료"));
    }
}
