package org.egovframe.backport.portal;

import java.util.List;

import org.egovframe.boot.access.service.EgovAccessService;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.security.core.Authentication;
import org.springframework.stereotype.Component;
import org.springframework.transaction.PlatformTransactionManager;
import org.springframework.transaction.support.TransactionTemplate;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.server.ResponseStatusException;

/** 쓰기 재기동 시 대기 목록을 기록 순서대로 다시 적용한다. 실패하면 예외로 드러낸다. */
@RestController
@RequestMapping("/api/resume")
public class PendingReplay {
    private final PendingQueue queue;
    private final WorkStore store;
    private final WorkSummary summary;
    private final JdbcTemplate jdbc;
    private final PlatformTransactionManager transactions;
    private final EgovAccessService access;

    public PendingReplay(PendingQueue queue, WorkStore store, WorkSummary summary, JdbcTemplate jdbc,
                         PlatformTransactionManager transactions, EgovAccessService access) {
        this.queue = queue;
        this.store = store;
        this.summary = summary;
        this.jdbc = jdbc;
        this.transactions = transactions;
        this.access = access;
    }

    // 승인 담당자만 호출할 수 있다. 기록이 없으면 아무것도 하지 않는다.
    @PostMapping
    public int run(Authentication actor) throws Exception {
        if (!PortalController.currentRole(actor, access.getAuthorityUser()).equals("APPROVER")) {
            throw new ResponseStatusException(org.springframework.http.HttpStatus.FORBIDDEN);
        }
        return new TransactionTemplate(transactions).execute(status -> {
            List<PendingQueue.Request> pending = queue.pending();
            for (var request : pending) {
                switch (request.action()) {
                    case "APPLY" -> {
                        var key = request.requestKey();
                        if (key == null) {
                            store.apply(request.actor(), request.title());
                        } else {
                            store.apply(request.actor(), request.title(), key);
                        }
                        queue.remove(request.id());
                    }
                    case "APPROVE" -> {
                        store.approve(request.requestId(), request.actor());
                        queue.remove(request.id());
                    }
                    case "ATTACH" -> {
                        jdbc.update("insert into work_attachment (request_id, filename, content) values (?, ?, ?)",
                                request.requestId(), request.filename(), request.content());
                        WorkAudit.record(jdbc, store.window(), request.requestId(), request.actor(), "ATTACH");
                        queue.remove(request.id());
                    }
                    case "SUMMARY" -> {
                        summary.refresh();
                        queue.remove(request.id());
                    }
                    default -> throw new IllegalStateException("알 수 없는 대기 기록: " + request.action());
                }
            }
            return pending.size();
        });
    }
}