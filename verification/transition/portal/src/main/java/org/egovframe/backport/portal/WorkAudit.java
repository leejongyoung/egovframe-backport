package org.egovframe.backport.portal;

import java.time.LocalDateTime;
import java.util.ArrayList;
import java.util.List;

import org.egovframe.boot.access.service.EgovAccessService;
import org.springframework.http.HttpStatus;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.security.core.Authentication;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.server.ResponseStatusException;

@RestController
public class WorkAudit {
    public record Entry(String actor, String action, String createdAt) {}

    private final JdbcTemplate jdbc;
    private final EgovAccessService access;

    public WorkAudit(JdbcTemplate jdbc, EgovAccessService access) {
        this.jdbc = jdbc;
        this.access = access;
    }

    // 업무 변경과 같은 트랜잭션에 추가한다. 기록 실패도 호출자에게 전파한다.
    static void record(JdbcTemplate jdbc, WriteWindow window, long id, String actor, String action) {
        window.requireOpen();
        jdbc.update("insert into work_audit (request_id, actor, action) values (?, ?, ?)", id, actor, action);
    }

    @GetMapping("/api/requests/{id}/audit")
    List<Entry> timeline(Authentication actor, @PathVariable long id) throws Exception {
        boolean approver = PortalController.currentRole(actor, access.getAuthorityUser()).equals("APPROVER");
        if (id <= 0) {
            throw new ResponseStatusException(HttpStatus.BAD_REQUEST);
        }
        // 이행 전 신청은 기록이 없을 수 있다. 같은 시각의 변경도 기록 번호 순으로 읽는다.
        return jdbc.query("""
                select r.applicant, a.actor, a.action, a.created_at
                from work_request r left join work_audit a on a.request_id = r.id
                where r.id = ? order by a.id
                """, rows -> {
            if (!rows.next()) {
                throw new ResponseStatusException(HttpStatus.NOT_FOUND);
            }
            if (!approver && !actor.getName().equals(rows.getString("applicant"))) {
                throw new ResponseStatusException(HttpStatus.FORBIDDEN);
            }
            var entries = new ArrayList<Entry>();
            do {
                String username = rows.getString("actor");
                if (username != null) {
                    entries.add(new Entry(username, rows.getString("action"),
                            rows.getObject("created_at", LocalDateTime.class).toString()));
                }
            } while (rows.next());
            return entries;
        }, id);
    }
}
