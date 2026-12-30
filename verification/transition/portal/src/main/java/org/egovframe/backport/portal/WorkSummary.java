package org.egovframe.backport.portal;

import java.time.Clock;
import java.time.LocalDate;

import org.springframework.jdbc.core.ConnectionCallback;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.stereotype.Component;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class WorkSummary {
    public record Report(String day, long pending, long approved) {}

    private static final String INSERT = """
            insert into work_summary (report_day, pending_count, approved_count) values (?, 0, 0)
            """;
    private final JdbcTemplate jdbc;
    private final Clock clock;
    private final String reserve;
    private final WriteWindow window;
    private final PendingQueue pending;

    public WorkSummary(JdbcTemplate jdbc, Clock clock, WriteWindow window, PendingQueue pending) {
        this.jdbc = jdbc;
        this.clock = clock;
        this.window = window;
        this.pending = pending;
        String product = jdbc.execute((ConnectionCallback<String>) connection ->
                connection.getMetaData().getDatabaseProductName());
        this.reserve = switch (product) {
            case "H2" -> """
                    merge into work_summary (report_day, pending_count, approved_count)
                    key (report_day) values (?, 0, 0)
                    """;
            case "PostgreSQL" -> INSERT + "on conflict (report_day) do update set pending_count = 0";
            case "MySQL", "MariaDB" -> INSERT + "on duplicate key update pending_count = 0";
            default -> throw new IllegalStateException("지원하지 않는 포털 DB: " + product);
        };
    }

    @Transactional
    public Report refresh() {
        if (window.paused()) {
            // 전환 중에는 거부만 하지 않고 기록한다. 재기동 뒤 기록 순서대로 다시 적용된다.
            pending.record("system", "SUMMARY", null, null, null, null, null);
            throw new IllegalStateException("업무 변경이 일시 중단되었습니다.");
        }
        LocalDate day = LocalDate.now(clock);
        // 정기·수동 실행이 겹쳐도 같은 날짜의 행을 먼저 잠근 뒤 최신 현황을 한 번에 읽는다.
        jdbc.update(reserve, day);
        Report report = jdbc.queryForObject("""
                select count(case when status = 'PENDING' then 1 end),
                       count(case when status = 'APPROVED' then 1 end)
                from work_request
                """, (row, index) -> new Report(day.toString(), row.getLong(1), row.getLong(2)));
        jdbc.update("""
                update work_summary set pending_count = ?, approved_count = ? where report_day = ?
                """, report.pending(), report.approved(), day);
        return report;
    }
}

// 중지 중에는 예약 시각이 와도 집계 트랜잭션을 시작하지 않는다.
@Component
class WorkSummaryJob {
    private final WriteWindow window;
    private final WorkSummary summary;

    WorkSummaryJob(WriteWindow window, WorkSummary summary) {
        this.window = window;
        this.summary = summary;
    }

    @Scheduled(cron = "${portal.summary.cron:0 0 0 * * *}", zone = WorkSummarySchedule.ZONE)
    public void run() {
        if (!window.paused()) {
            summary.refresh();
        }
    }
}
