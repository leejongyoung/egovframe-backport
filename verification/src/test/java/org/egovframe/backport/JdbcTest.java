package org.egovframe.backport;

import java.util.Arrays;
import java.util.Collections;
import java.util.List;

import org.junit.After;
import org.junit.Before;
import org.junit.Test;
import org.springframework.dao.DuplicateKeyException;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.jdbc.datasource.DataSourceTransactionManager;
import org.springframework.jdbc.datasource.embedded.EmbeddedDatabase;
import org.springframework.jdbc.datasource.embedded.EmbeddedDatabaseBuilder;
import org.springframework.jdbc.datasource.embedded.EmbeddedDatabaseType;
import org.springframework.transaction.TransactionDefinition;
import org.springframework.transaction.support.TransactionTemplate;

import static org.junit.Assert.assertEquals;
import static org.junit.Assert.assertThrows;

/** 방문 신청을 저장한 뒤 트랜잭션 경계마다 실제로 조회되는 인원을 비교한다. */
public class JdbcTest {
    private final EmbeddedDatabase database = new EmbeddedDatabaseBuilder()
            .setType(EmbeddedDatabaseType.H2).generateUniqueName(true).build();
    private final JdbcTemplate jdbc = new JdbcTemplate(database);
    private final DataSourceTransactionManager manager = new DataSourceTransactionManager(database);
    private final TransactionTemplate transaction = new TransactionTemplate(manager);

    @Before
    public void createApplications() {
        jdbc.execute("create table visit_application (id integer primary key, people integer not null)");
    }

    @After
    public void shutDownDatabase() {
        database.shutdown();
    }

    @Test
    public void anotherTransactionSeesTheApplicationOnlyAfterCommit() {
        TransactionTemplate reader = new TransactionTemplate(manager);
        reader.setPropagationBehavior(TransactionDefinition.PROPAGATION_REQUIRES_NEW);
        reader.setIsolationLevel(TransactionDefinition.ISOLATION_READ_COMMITTED);

        transaction.executeWithoutResult(status -> {
            apply(1, 3);
            assertEquals(Collections.singletonList(3), people());
            assertEquals(Collections.emptyList(), reader.execute(read -> people()));
        });
        assertEquals(Collections.singletonList(3), reader.execute(read -> people()));
    }

    @Test
    public void duplicateApplicationRollsBackEarlierInsertButKeepsCommittedData() {
        apply(1, 2);
        assertThrows(DuplicateKeyException.class, () -> transaction.executeWithoutResult(status -> {
            apply(2, 3);
            assertEquals(Arrays.asList(2, 3), people());
            apply(1, 4);
        }));
        assertEquals(Collections.singletonList(2), people());
    }

    @Test
    public void nestedRollbackKeepsOuterApplicationsOnBothSidesOfTheSavepoint() {
        TransactionTemplate nested = new TransactionTemplate(manager);
        nested.setPropagationBehavior(TransactionDefinition.PROPAGATION_NESTED);

        transaction.executeWithoutResult(outer -> {
            apply(1, 2);
            nested.executeWithoutResult(inner -> {
                apply(2, 3);
                assertEquals(Arrays.asList(2, 3), people());
                inner.setRollbackOnly();
            });
            assertEquals(Collections.singletonList(2), people());
            apply(3, 4);
        });
        assertEquals(Arrays.asList(2, 4), people());
    }

    private void apply(int id, int people) {
        jdbc.update("insert into visit_application (id, people) values (?, ?)", id, people);
    }

    private List<Integer> people() {
        return jdbc.queryForList("select people from visit_application order by id", Integer.class);
    }
}
