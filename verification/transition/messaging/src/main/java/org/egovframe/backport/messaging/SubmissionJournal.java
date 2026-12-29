package org.egovframe.backport.messaging;

import org.springframework.context.annotation.DependsOn;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.messaging.support.MessageBuilder;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.transaction.support.TransactionSynchronization;
import org.springframework.transaction.support.TransactionSynchronizationManager;

/** 입력 원문은 DB에 기록하고 커밋 후에만 변환한다. 프로세스 중단 시 재전송은 보장하지 않는다. */
@Service
@DependsOn("submissions")
public class SubmissionJournal {
    private final JdbcTemplate jdbc;
    private final SubmissionFlow.Intake intake;

    SubmissionJournal(JdbcTemplate jdbc, SubmissionFlow.Intake intake) {
        this.jdbc = jdbc;
        this.intake = intake;
    }

    @Transactional
    public void append(int position, String stage, byte[] body) {
        // 호출자가 커밋 전에 입력 버퍼를 재사용해도 기록과 전달 내용이 같아야 한다.
        byte[] snapshot = body.clone();
        jdbc.update("insert into submission_log (entry_id, stage, body) values (?, ?, ?)",
                position, stage, snapshot);
        TransactionSynchronizationManager.registerSynchronization(new TransactionSynchronization() {
            @Override
            public void afterCommit() {
                intake.send(MessageBuilder.withPayload(snapshot)
                        .setHeader("stage", stage)
                        .setHeader("position", position)
                        .build());
            }
        });
    }
}
