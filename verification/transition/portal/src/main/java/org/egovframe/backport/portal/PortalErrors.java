package org.egovframe.backport.portal;

import java.net.URI;
import java.time.OffsetDateTime;

import org.springframework.http.ProblemDetail;
import org.springframework.http.ResponseEntity;
import org.springframework.web.ErrorResponse;
import org.springframework.web.HttpRequestMethodNotSupportedException;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.RestControllerAdvice;
import org.springframework.web.server.ResponseStatusException;

@RestControllerAdvice
public class PortalErrors {
    private static final URI BLANK = URI.create("about:blank");

    // 405는 컨트롤러를 고르기 전에 발생한다. Security 필터의 거부 응답은 처리하지 않는다.
    @ExceptionHandler({ResponseStatusException.class, HttpRequestMethodNotSupportedException.class})
    ResponseEntity<ProblemDetail> problem(ErrorResponse error) {
        var status = error.getStatusCode();
        var problem = ProblemDetail.forStatus(status);
        // Framework 7에서도 기존 소비자가 읽는 type 키를 생략하지 않는다.
        problem.setType(BLANK);
        problem.setDetail(switch (status.value()) {
            case 400 -> "신청 제목 또는 승인 번호를 확인해 주세요.";
            case 403 -> "이 작업을 수행할 권한이 없습니다.";
            case 405 -> "The request method is not supported for this resource.";
            case 409 -> "승인할 수 없는 신청입니다.";
            default -> problem.getTitle();
        });
        problem.setProperty("timestamp", OffsetDateTime.now().toString());
        return new ResponseEntity<>(problem, error.getHeaders(), status);
    }
}
