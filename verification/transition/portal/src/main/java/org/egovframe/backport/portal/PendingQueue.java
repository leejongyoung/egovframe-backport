package org.egovframe.backport.portal;

import java.time.LocalDateTime;
import java.util.List;

import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.jdbc.core.RowMapper;
import org.springframework.jdbc.support.GeneratedKeyHolder;
import org.springframework.stereotype.Component;
import org.springframework.transaction.PlatformTransactionManager;
import org.springframework.transaction.TransactionDefinition;
import org.springframework.transaction.support.TransactionTemplate;

/** 전환 중에도 쓰기를 거부만 하지 않고 기록한다. 기록 순서를 지키고 한 건씩 지운다. */
@Component
public class PendingQueue {
    public record Request(long id, String actor, String action, String title, String requestKey, Long requestId,
                          String filename, byte[] content, LocalDateTime createdAt) {
    }

    private static final RowMapper<Request> MAPPER = (row, index) -> new Request(
            row.getLong("id"), row.getString("actor"), row.getString("action"), row.getString("title"),
            row.getString("request_key"), row.getLong("request_id"),
            row.getString("filename"), row.getBytes("content"),
            row.getObject("created_at", LocalDateTime.class));
    private static final String SELECT = """
            select id, actor, action, title, request_key, request_id, filename, content, created_at
            from pending_request order by id
            """;

    private final JdbcTemplate jdbc;
    private final TransactionTemplate independent;

    public PendingQueue(JdbcTemplate jdbc, PlatformTransactionManager manager) {
        this.jdbc = jdbc;
        // 쓰기 경로가 예외로 롤백해도 대기 기록은 남는다. 새 트랜잭션으로 독립 커밋한다.
        this.independent = new TransactionTemplate(manager);
        this.independent.setPropagationBehavior(TransactionDefinition.PROPAGATION_REQUIRES_NEW);
    }

    /** 대기 중인 쓰기 한 건을 남긴다. 재기동 뒤 기록 순서대로 다시 적용된다. */
    public long record(String actor, String action, String title, String requestKey, Long requestId,
                       String filename, byte[] content) {
        var keys = new GeneratedKeyHolder();
        independent.executeWithoutResult(status -> jdbc.update(connection -> {
            var statement = connection.prepareStatement("""
                    insert into pending_request (actor, action, title, request_key, request_id, filename, content)
                    values (?, ?, ?, ?, ?, ?, ?)
                    """, new String[] {"id"});
            statement.setString(1, actor);
            statement.setString(2, action);
            statement.setString(3, title);
            statement.setString(4, requestKey);
            if (requestId == null) {
                statement.setNull(5, java.sql.Types.BIGINT);
            } else {
                statement.setLong(5, requestId);
            }
            statement.setString(6, filename);
            statement.setBytes(7, content);
            return statement;
        }, keys));
        return keys.getKey().longValue();
    }

    /** 기록을 오래된 순서부터 읽는다. */
    public List<Request> pending() {
        return jdbc.query(SELECT, MAPPER);
    }

    /** 지정한 기록을 하나 지운다. 다시 적용한 뒤에만 호출한다. */
    public void remove(long id) {
        if (jdbc.update("delete from pending_request where id = ?", id) != 1) {
            throw new IllegalStateException("대기 중인 쓰기 기록이 사라졌습니다.");
        }
    }
}