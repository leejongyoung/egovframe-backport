package org.egovframe.backport;

import java.sql.Connection;
import java.sql.DatabaseMetaData;
import java.sql.SQLException;
import java.util.Collections;
import java.util.List;

import org.junit.After;
import org.junit.BeforeClass;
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
import static org.junit.Assert.assertTrue;

public class DatabaseTest {
    private EmbeddedDatabase database;
    private JdbcTemplate jdbc;
    private TransactionTemplate writer;

    @BeforeClass
    public static void verifyRuntime() {
        String line = System.getProperty("egov.line");
        boolean line43 = "4.3.2".equals(line);
        assertTrue("egov.line=" + line, line43 || "5.1.0-Beta-2".equals(line));
        assertEquals(line43 ? "1.8" : "17", System.getProperty("java.specification.version"));
        assertEquals(System.getProperty("egov.framework"), JdbcTemplate.class.getPackage().getImplementationVersion());
    }

    private void open(EmbeddedDatabaseType type) throws SQLException {
        database = new EmbeddedDatabaseBuilder().setType(type).generateUniqueName(true).build();
        boolean h2 = type == EmbeddedDatabaseType.H2;
        try (Connection connection = database.getConnection()) {
            DatabaseMetaData metadata = connection.getMetaData();
            assertEquals(h2 ? "H2" : "HSQL Database Engine", metadata.getDatabaseProductName());
            assertTrue(metadata.getURL().startsWith(h2 ? "jdbc:h2:mem:" : "jdbc:hsqldb:mem:"));
            assertEquals(System.getProperty(h2 ? "h2.version" : "hsqldb.version"),
                    metadata.getDatabaseProductVersion().split(" ", 2)[0]);
        }
        jdbc = new JdbcTemplate(database);
        writer = new TransactionTemplate(new DataSourceTransactionManager(database));
        jdbc.execute("create table visit (id integer primary key, visitor varchar(40) not null, city varchar(40) not null)");
    }

    @After
    public void shutdown() {
        if (database != null) {
            database.shutdown();
        }
    }

    @Test
    public void h2KoreanCrud() throws SQLException {
        open(EmbeddedDatabaseType.H2);
        koreanCrud();
    }

    @Test
    public void hsqldbKoreanCrud() throws SQLException {
        open(EmbeddedDatabaseType.HSQL);
        koreanCrud();
    }

    @Test
    public void h2DuplicateRollsBack() throws SQLException {
        open(EmbeddedDatabaseType.H2);
        duplicateRollsBack();
    }

    @Test
    public void hsqldbDuplicateRollsBack() throws SQLException {
        open(EmbeddedDatabaseType.HSQL);
        duplicateRollsBack();
    }

    @Test
    public void h2ReadCommitted() throws SQLException {
        open(EmbeddedDatabaseType.H2);
        readCommitted();
    }

    @Test
    public void hsqldbReadCommitted() throws SQLException {
        open(EmbeddedDatabaseType.HSQL);
        // 작성자의 잠금 해제를 기다리지 않고 커밋 직전의 값을 읽는다.
        jdbc.execute("set database transaction control mvcc");
        readCommitted();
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

    private void koreanCrud() {
        insert(1);
        assertEquals(Collections.singletonList("1:김하늘:서울"), visits());
        move();
        assertEquals(Collections.singletonList("1:김하늘:대전"), visits());
        assertEquals(1, jdbc.update("delete from visit where id = ?", 1));
        assertEquals(Collections.emptyList(), visits());
    }

    private void duplicateRollsBack() {
        insert(1);
        assertThrows(DuplicateKeyException.class, () -> writer.executeWithoutResult(status -> {
            move();
            assertEquals(Collections.singletonList("1:김하늘:대전"), visits());
            insert(2);
            insert(1);
        }));
        assertEquals(Collections.singletonList("1:김하늘:서울"), visits());
    }

    private void readCommitted() {
        TransactionTemplate reader = new TransactionTemplate(writer.getTransactionManager());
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
