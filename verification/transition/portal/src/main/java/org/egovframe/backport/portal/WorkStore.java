package org.egovframe.backport.portal;

import java.util.List;

import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.jdbc.core.RowMapper;
import org.springframework.jdbc.support.GeneratedKeyHolder;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

/** 신청자는 본인 신청만, 승인자는 전체 신청을 최신 접수 순으로 조회한다. */
@Service
public class WorkStore {
    public record Item(long id, String title, String owner, String status) {}

    private static final RowMapper<Item> ITEM = (row, index) -> new Item(
            row.getLong("id"), row.getString("title"), row.getString("applicant"), row.getString("status"));
    private static final String SELECT = "select id, title, applicant, status from work_request";
    private static final String ALL = SELECT + " order by id desc";
    private static final String MINE = SELECT + " where applicant = ? order by id desc";
    private final JdbcTemplate jdbc;
    private final WriteWindow window;

    public WorkStore(JdbcTemplate jdbc, WriteWindow window) {
        this.jdbc = jdbc;
        this.window = window;
    }

    @Transactional(readOnly = true)
    public List<Item> list(String username, boolean approver) {
        return approver ? jdbc.query(ALL, ITEM) : jdbc.query(MINE, ITEM, username);
    }

    @Transactional(readOnly = true)
    public List<Item> list(String username, boolean approver, int maxRows) {
        return approver
                ? jdbc.query(ALL + " limit ?", ITEM, maxRows)
                : jdbc.query(MINE + " limit ?", ITEM, username, maxRows);
    }

    @Transactional
    public Item apply(String username, String title) {
        return apply(username, title, null);
    }

    // 제목은 중복 가능하다. 신청자별 재전송만 DB의 고유 제약으로 거부한다.
    @Transactional
    public Item apply(String username, String title, String key) {
        window.requireOpen();
        var keys = new GeneratedKeyHolder();
        jdbc.update(connection -> {
            var statement = connection.prepareStatement(
                    "insert into work_request (applicant, title, request_key) values (?, ?, ?)",
                    new String[] {"id"});
            statement.setString(1, username);
            statement.setString(2, title);
            statement.setString(3, key);
            return statement;
        }, keys);
        long id = keys.getKey().longValue();
        WorkAudit.record(jdbc, window, id, username, "APPLY");
        return new Item(id, title, username, "PENDING");
    }

    @Transactional
    public Item approve(long id, String approver) {
        window.requireOpen();
        int changed = jdbc.update("""
                update work_request set status = 'APPROVED', approved_by = ?
                where id = ? and status = 'PENDING'
                """, approver, id);
        if (changed == 0) {
            throw new IllegalStateException("승인 대기 중인 신청이 아닙니다.");
        }
        WorkAudit.record(jdbc, window, id, approver, "APPROVE");
        return jdbc.queryForObject(SELECT + " where id = ?", ITEM, id);
    }
}
