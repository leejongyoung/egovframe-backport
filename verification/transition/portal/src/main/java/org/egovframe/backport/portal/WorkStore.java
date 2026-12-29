package org.egovframe.backport.portal;

import java.util.List;

import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.jdbc.core.RowMapper;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

/** 신청자는 본인 신청만, 승인자는 전체 신청을 최신 접수 순으로 조회한다. */
@Service
public class WorkStore {
    public record Item(long id, String title, String owner, String status) {}

    private static final RowMapper<Item> ITEM = (row, index) -> new Item(
            row.getLong("id"), row.getString("title"), row.getString("applicant"), row.getString("status"));
    private static final String SELECT = "select id, title, applicant, status from ";
    private final JdbcTemplate jdbc;

    public WorkStore(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @Transactional(readOnly = true)
    public List<Item> list(String username, boolean approver) {
        return approver
                ? jdbc.query(SELECT + "work_request order by id desc", ITEM)
                : jdbc.query(SELECT + "work_request where applicant = ? order by id desc", ITEM, username);
    }

    // H2 FINAL TABLE로 이번 문장이 작성한 행만 돌려받는다. 같은 제목의 동시 신청도 구분된다.
    @Transactional
    public Item apply(String username, String title) {
        return jdbc.queryForObject(SELECT + """
                final table (
                    insert into work_request (applicant, title) values (?, ?)
                )
                """, ITEM, username, title);
    }

    @Transactional
    public Item approve(long id, String approver) {
        var changed = jdbc.query(SELECT + """
                final table (
                    update work_request set status = 'APPROVED', approved_by = ?
                    where id = ? and status = 'PENDING'
                )
                """, ITEM, approver, id);
        if (changed.isEmpty()) {
            throw new IllegalStateException("승인 대기 중인 신청이 아닙니다.");
        }
        return changed.get(0);
    }
}
