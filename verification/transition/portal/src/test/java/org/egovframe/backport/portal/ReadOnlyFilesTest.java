package org.egovframe.backport.portal;

import java.io.ByteArrayInputStream;
import java.util.List;

import org.apache.poi.xssf.usermodel.XSSFWorkbook;
import org.junit.jupiter.api.AfterAll;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.TestInstance;
import org.springframework.boot.builder.SpringApplicationBuilder;
import org.springframework.context.ConfigurableApplicationContext;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.mock.web.MockHttpServletResponse;
import org.springframework.mock.web.MockMultipartFile;
import org.springframework.security.authentication.UsernamePasswordAuthenticationToken;
import org.springframework.security.core.Authentication;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.transaction.PlatformTransactionManager;
import org.springframework.transaction.support.TransactionTemplate;
import org.springframework.util.LinkedMultiValueMap;
import org.springframework.web.multipart.MultipartFile;

import static org.junit.jupiter.api.Assertions.assertArrayEquals;
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;

@TestInstance(TestInstance.Lifecycle.PER_CLASS)
class ReadOnlyFilesTest {
    private final ConfigurableApplicationContext context = new SpringApplicationBuilder(PortalApplication.class)
            .properties(StarterBindings.defaults()).run("--server.port=0", "--portal.paused=true");
    private final JdbcTemplate jdbc = context.getBean(JdbcTemplate.class);
    private final WorkStore store = context.getBean(WorkStore.class);
    private final TransactionTemplate transactions = new TransactionTemplate(context.getBean(PlatformTransactionManager.class));
    private final Authentication editor = UsernamePasswordAuthenticationToken.authenticated(
            "editor", null, List.of(new SimpleGrantedAuthority("ROLE_EDITOR")));

    @AfterAll
    void close() {
        context.close();
    }

    @Test
    void pausedAttachmentRejectsBeforeInsertAndStillServesExistingBytes() throws Exception {
        var attachments = context.getBean(AttachmentController.class);
        long id = store.list(editor.getName(), false).stream().filter(item -> item.status().equals("PENDING"))
                .findFirst().orElseThrow().id();
        var files = new LinkedMultiValueMap<String, MultipartFile>();
        files.add("file", new MockMultipartFile("file", "신규.bin", null, new byte[]{1, 2}));
        transactions.executeWithoutResult(status -> {
            assertThrows(IllegalStateException.class, () -> attachments.upload(editor, id, files));
            // 감사 단계에서 막힌 INSERT가 롤백으로 가려지지 않도록 같은 연결에서 먼저 확인한다.
            assertEquals(0, jdbc.queryForObject("select count(*) from work_attachment", Integer.class));
            assertEquals(0, jdbc.queryForObject("select count(*) from work_audit", Integer.class));
            assertTrue(status.isRollbackOnly());
            status.setRollbackOnly();
        });

        byte[] original = {0, -1, 42};
        jdbc.update("insert into work_attachment (request_id, filename, content) values (?, ?, ?)",
                id, "기존.bin", original);
        var response = attachments.download(editor, id);
        assertEquals("기존.bin", response.getHeaders().getContentDisposition().getFilename());
        assertArrayEquals(original, response.getBody());
    }

    @Test
    void pausedExportRemainsReadableButCannotBeImportedEvenInAnExistingTransaction() throws Exception {
        var spreadsheets = context.getBean(SpreadsheetController.class);
        var before = store.list(editor.getName(), false);
        var response = new MockHttpServletResponse();
        spreadsheets.download(editor, response);
        byte[] exported = response.getContentAsByteArray();
        try (var workbook = new XSSFWorkbook(new ByteArrayInputStream(exported))) {
            var sheet = workbook.getSheetAt(0);
            assertEquals("제목", sheet.getRow(0).getCell(0).getStringCellValue());
            assertTrue(before.size() > 1);
            assertEquals(before.size(), sheet.getLastRowNum());
            for (int i = 0; i < before.size(); i++) {
                var item = before.get(i);
                var row = sheet.getRow(i + 1);
                assertEquals(item.title(), row.getCell(0).getStringCellValue());
                assertEquals(item.owner(), row.getCell(1).getStringCellValue());
                assertEquals(item.status(), row.getCell(2).getStringCellValue());
            }
        }
        var file = new MockMultipartFile("file", "requests.xlsx", response.getContentType(), exported);
        transactions.executeWithoutResult(status -> {
            assertThrows(IllegalStateException.class, () -> spreadsheets.upload(editor, List.of(file)));
            // 첫 행의 저장 트랜잭션에 들어간 뒤 거절하면 호출자의 트랜잭션도 롤백 대상으로 바뀐다.
            assertFalse(status.isRollbackOnly());
        });
        assertEquals(before, store.list(editor.getName(), false));
        assertEquals(0, jdbc.queryForObject("select count(*) from work_audit", Integer.class));
    }
}
