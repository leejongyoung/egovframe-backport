package org.egovframe.backport;

import java.sql.Connection;
import java.sql.DatabaseMetaData;
import java.sql.SQLException;

import org.junit.After;
import org.junit.Test;
import org.springframework.jdbc.datasource.embedded.EmbeddedDatabase;
import org.springframework.jdbc.datasource.embedded.EmbeddedDatabaseBuilder;
import org.springframework.jdbc.datasource.embedded.EmbeddedDatabaseType;

import static org.junit.Assert.assertEquals;
import static org.junit.Assert.assertTrue;

public class DatabaseTest extends JdbcScenarios {
    private EmbeddedDatabase database;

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
        initialize(database);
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
}
