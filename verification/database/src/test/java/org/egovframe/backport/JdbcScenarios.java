package org.egovframe.backport;

import java.util.Collections;
import java.util.List;
import javax.sql.DataSource;

import org.junit.BeforeClass;
import org.springframework.dao.DuplicateKeyException;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.jdbc.datasource.DataSourceTransactionManager;
import org.springframework.transaction.TransactionDefinition;
import org.springframework.transaction.support.TransactionTemplate;

import static org.junit.Assert.assertEquals;
import static org.junit.Assert.assertThrows;
import static org.junit.Assert.assertTrue;

public abstract class JdbcScenarios {
    JdbcTemplate jdbc;
    private TransactionTemplate writer;

    @BeforeClass
    public static void verifyRuntime() {
        String line = System.getProperty("egov.line");
        boolean line43 = "4.3.2".equals(line);
        assertTrue("egov.line=" + line, line43 || "5.1.0-Beta-2".equals(line));
        assertEquals(line43 ? "1.8" : "17", System.getProperty("java.specification.version"));
        assertEquals(System.getProperty("egov.framework"), JdbcTemplate.class.getPackage().getImplementationVersion());
    }

    final void initialize(DataSource database) {
        jdbc = new JdbcTemplate(database);
        writer = new TransactionTemplate(new DataSourceTransactionManager(database));
        writer.setTimeout(10);
        jdbc.execute("create table visit (id integer primary key, visitor varchar(40) not null, city varchar(40) not null)");
    }

    private void insert(int id) {
        assertEquals(1, jdbc.update("insert into visit (id, visitor, city) values (?, ?, ?)", id, "김하늘", "서울"));
    }

    private void move() {
        assertEquals(1, jdbc.update("update visit set city = ? where id = ?", "대전", 1));
    }

    private List<String> visits() {
        return jdbc.query("select id, visitor, city from visit order by id",
                (row, index) -> row.getInt(1) + ":" + row.getString(2) + ":" + row.getString(3));
    }

    final void koreanCrud() {
        insert(1);
        assertEquals(Collections.singletonList("1:김하늘:서울"), visits());
        move();
        assertEquals(Collections.singletonList("1:김하늘:대전"), visits());
        assertEquals(1, jdbc.update("delete from visit where id = ?", 1));
        assertEquals(Collections.emptyList(), visits());
    }

    final void duplicateRollsBack() {
        insert(1);
        assertThrows(DuplicateKeyException.class, () -> writer.executeWithoutResult(status -> {
            move();
            assertEquals(Collections.singletonList("1:김하늘:대전"), visits());
            insert(2);
            insert(1);
        }));
        assertEquals(Collections.singletonList("1:김하늘:서울"), visits());
    }

    final void readCommitted() {
        TransactionTemplate reader = new TransactionTemplate(writer.getTransactionManager());
        reader.setTimeout(10);
        reader.setPropagationBehavior(TransactionDefinition.PROPAGATION_REQUIRES_NEW);
        reader.setIsolationLevel(TransactionDefinition.ISOLATION_READ_COMMITTED);
        insert(1);
        writer.executeWithoutResult(status -> {
            move();
            assertEquals(Collections.singletonList("1:김하늘:대전"), visits());
            assertEquals(Collections.singletonList("1:김하늘:서울"), reader.execute(read -> visits()));
        });
        assertEquals(Collections.singletonList("1:김하늘:대전"), reader.execute(read -> visits()));
    }
}
