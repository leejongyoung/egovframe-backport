package org.egovframe.backport.portal;

import java.net.URI;
import java.time.OffsetDateTime;

import org.springframework.http.HttpStatus;
import org.springframework.http.ProblemDetail;
import org.springframework.http.ResponseEntity;
import org.springframework.jdbc.CannotGetJdbcConnectionException;
import org.springframework.transaction.CannotCreateTransactionException;
import org.springframework.web.ErrorResponse;
import org.springframework.web.HttpRequestMethodNotSupportedException;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.RestControllerAdvice;
import org.springframework.web.context.request.ServletWebRequest;
import org.springframework.web.context.request.WebRequest;
import org.springframework.web.server.ResponseStatusException;

@RestControllerAdvice
public class PortalErrors {
    private static final URI BLANK = URI.create("about:blank");

    // 읽기 전용 전환과 달리 DB 연결 중단 시에는 조회도 불가능하다. SQL이나 접속 정보를 보내지 않는다.
    @ExceptionHandler({CannotGetJdbcConnectionException.class, CannotCreateTransactionException.class})
    ResponseEntity<ProblemDetail> unavailable(WebRequest request) {
        return unavailable(request, "업무 DB에 연결할 수 없습니다. 복구 후 처리 내역을 확인하세요.");
    }

    // 전환 중 쓰기 거부도 같은 경로로 남긴다. 대기 기록은 이미 커밋된 뒤라 재기동 뒤 재적용된다.
    @ExceptionHandler(IllegalStateException.class)
    ResponseEntity<ProblemDetail> paused(WebRequest request) {
        return unavailable(request, "업무 변경이 일시 중단되었습니다.");
    }

    private static ResponseEntity<ProblemDetail> unavailable(WebRequest request, String detail) {
        var status = HttpStatus.SERVICE_UNAVAILABLE;
        var problem = ProblemDetail.forStatusAndDetail(status, detail);
        problem.setType(BLANK);
        // Framework 7.1.1 MVC 기본 예외 처리기는 instance를 자동 설정하지만 4.2.1 체인에서는
        // 설정하지 않는다. 소비자가 읽는 응답 구조를 유지하려 명시적으로 설정한다.
        if (request instanceof ServletWebRequest servletRequest) {
            var path = servletRequest.getRequest().getRequestURI();
            problem.setInstance(URI.create(path));
        }
        problem.setProperty("timestamp", OffsetDateTime.now().toString());
        return ResponseEntity.status(status).body(problem);
    }

    // 405는 컨트롤러를 고르기 전에 발생한다. Security 필터의 거부 응답은 처리하지 않는다.
    @ExceptionHandler({ResponseStatusException.class, HttpRequestMethodNotSupportedException.class})
    ResponseEntity<ProblemDetail> problem(ErrorResponse error, WebRequest request) {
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
        // Framework 7.1.1 MVC 기본 예외 처리기는 instance를 자동 설정하지만 4.2.1 체인에서는
        // 설정하지 않는다. 소비자가 읽는 응답 구조를 유지하려 명시적으로 설정한다.
        if (request instanceof ServletWebRequest servletRequest) {
            var path = servletRequest.getRequest().getRequestURI();
            problem.setInstance(URI.create(path));
        }
        problem.setProperty("timestamp", OffsetDateTime.now().toString());
        return new ResponseEntity<>(problem, error.getHeaders(), status);
    }
}
