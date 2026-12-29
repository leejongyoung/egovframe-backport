package org.egovframe.backport;

import java.sql.Connection;
import java.sql.DatabaseMetaData;
import java.sql.SQLException;

import org.junit.After;
import org.junit.Before;
import org.junit.Test;
import org.springframework.jdbc.datasource.DriverManagerDataSource;

import static org.junit.Assert.assertEquals;
import static org.junit.Assert.assertTrue;

public class ServerDatabaseIT extends JdbcScenarios {
    private boolean created;

    @Before
    public void open() throws SQLException {
        String engine = System.getProperty("db.engine");
        boolean postgres = "postgresql".equals(engine);
        assertTrue(postgres || "mariadb".equals(engine));
        String url = System.getenv("EGOV_DB_URL");
        String user = System.getenv("EGOV_DB_USER");
        String password = System.getenv("EGOV_DB_PASSWORD");
        assertTrue("임시 DB 실행 스크립트를 사용하세요.", url != null &&
                url.matches("jdbc:" + engine + "://127\\.0\\.0\\.1:[1-9][0-9]{0,4}/[A-Za-z0-9_]+"));
        assertTrue(user != null && !user.isEmpty() && password != null && !password.isEmpty());
        DriverManagerDataSource source = new DriverManagerDataSource(url, user, password);
        try (Connection connection = source.getConnection()) {
            DatabaseMetaData metadata = connection.getMetaData();
            assertEquals(postgres ? "PostgreSQL" : "MariaDB", metadata.getDatabaseProductName());
            assertEquals(url.substring(url.lastIndexOf('/') + 1), connection.getCatalog());
            assertTrue(metadata.supportsTransactions());
            assertTrue(metadata.supportsTransactionIsolationLevel(Connection.TRANSACTION_READ_COMMITTED));
            System.out.printf("%s %s · %s %s%n", metadata.getDatabaseProductName(),
                    metadata.getDatabaseProductVersion(), metadata.getDriverName(), metadata.getDriverVersion());
        }
        initialize(source);
        created = true;
    }

    @After
    public void dropOwnedTable() {
        if (created) {
            jdbc.execute("drop table visit");
        }
    }

    @Test
    public void roundTripKoreanText() {
        koreanCrud();
    }

    @Test
    public void rollbackAllWritesOnDuplicateKey() {
        duplicateRollsBack();
    }

    @Test
    public void newConnectionSeesOnlyCommittedRows() {
        readCommitted();
    }
}
