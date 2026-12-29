package org.egovframe.backport.portal;

import java.io.ByteArrayInputStream;
import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.util.List;
import java.util.UUID;
import java.util.function.Consumer;

import com.jayway.jsonpath.JsonPath;
import jakarta.servlet.Filter;
import jakarta.servlet.ServletException;
import org.apache.poi.ss.usermodel.CellType;
import org.apache.poi.ss.usermodel.Sheet;
import org.apache.poi.xssf.usermodel.XSSFWorkbook;
import org.junit.jupiter.api.AfterAll;
import org.junit.jupiter.api.BeforeAll;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.TestInstance;
import org.springframework.boot.builder.SpringApplicationBuilder;
import org.springframework.context.ConfigurableApplicationContext;
import org.springframework.dao.DataIntegrityViolationException;
import org.springframework.http.HttpHeaders;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.mock.web.MockHttpSession;
import org.springframework.mock.web.MockMultipartFile;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.web.servlet.ResultActions;
import org.springframework.test.web.servlet.setup.MockMvcBuilders;
import org.springframework.web.context.WebApplicationContext;

import static java.nio.charset.StandardCharsets.UTF_8;
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertInstanceOf;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.multipart;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.forwardedUrl;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.redirectedUrl;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@TestInstance(TestInstance.Lifecycle.PER_CLASS)
class SpreadsheetControllerTest {
    private static final String PATH = "/api/requests.xlsx";
    private static final String XLSX = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet";
    private final String password = UUID.randomUUID().toString();
    private final ConfigurableApplicationContext context = new SpringApplicationBuilder(PortalApplication.class)
            .properties(StarterBindings.defaults()).run("--server.port=0", "--portal.demoPassword=" + password);
    private final MockMvc mvc = MockMvcBuilders.webAppContextSetup((WebApplicationContext) context)
            .addFilters(context.getBean("springSecurityFilterChain", Filter.class)).build();
    private final WorkStore store = context.getBean(WorkStore.class);
    private final JdbcTemplate jdbc = context.getBean(JdbcTemplate.class);
    private MockHttpSession editor;
    private MockHttpSession approver;

    @BeforeAll
    void sessions() throws Exception {
        editor = login("editor");
        approver = login("approver");
    }

    @AfterAll
    void close() {
        context.close();
    }

    private String csrf(MockHttpSession session) throws Exception {
        var response = mvc.perform(get("/public/csrf").session(session)).andExpect(status().isOk())
                .andReturn().getResponse();
        return JsonPath.read(response.getContentAsString(UTF_8), "$.token");
    }

    private MockHttpSession login(String username) throws Exception {
        var session = new MockHttpSession();
        var request = mvc.perform(post("/loginProcess").session(session).param("_csrf", csrf(session))
                        .param("username", username).param("password", password))
                .andExpect(redirectedUrl("/")).andReturn().getRequest();
        return (MockHttpSession) request.getSession(false);
    }

    private byte[] download(MockHttpSession session) throws Exception {
        var response = mvc.perform(get(PATH).session(session)).andExpect(status().isOk()).andReturn().getResponse();
        assertEquals(XLSX, response.getContentType());
        assertEquals("attachment; filename=\"requests.xlsx\"", response.getHeader(HttpHeaders.CONTENT_DISPOSITION));
        return response.getContentAsByteArray();
    }

    private static MockMultipartFile file(byte[] bytes) {
        return new MockMultipartFile("file", "requests.xlsx", XLSX, bytes);
    }

    private ResultActions upload(MockHttpSession session, byte[] bytes) throws Exception {
        return mvc.perform(multipart(PATH).file(file(bytes)).session(session).header("X-CSRF-TOKEN", csrf(session)));
    }

    private static byte[] workbook(Consumer<Sheet> edit) throws IOException {
        try (var book = new XSSFWorkbook()) {
            var sheet = book.createSheet();
            sheet.createRow(0).createCell(0).setCellValue("제목");
            sheet.createRow(1).createCell(0).setCellValue("첫 신청");
            edit.accept(sheet);
            var output = new ByteArrayOutputStream();
            book.write(output);
            return output.toByteArray();
        }
    }

    @Test
    void scopedDownloadReimportsLiteralTitlesButNotTheOwnerOrApproval() throws Exception {
        store.apply("editor", "=1+2");
        var original = store.list("editor", false);
        var foreign = store.apply("branch", "민원실 이전");
        store.approve(foreign.id(), "approver");
        try (var book = new XSSFWorkbook(new ByteArrayInputStream(download(editor)))) {
            var sheet = book.getSheetAt(0);
            assertEquals("제목", sheet.getRow(0).getCell(0).getStringCellValue());
            assertEquals(original.size(), sheet.getLastRowNum());
            for (int i = 0; i < original.size(); i++) {
                assertEquals(original.get(i).title(), sheet.getRow(i + 1).getCell(0).getStringCellValue());
            }
            var title = sheet.getRow(1).getCell(0);
            assertEquals(CellType.STRING, title.getCellType());
            assertEquals("=1+2", title.getStringCellValue());
        }
        var all = download(approver);
        try (var book = new XSSFWorkbook(new ByteArrayInputStream(all))) {
            var first = book.getSheetAt(0).getRow(1);
            assertEquals(foreign.title(), first.getCell(0).getStringCellValue());
            assertEquals("branch", first.getCell(1).getStringCellValue());
            assertEquals("APPROVED", first.getCell(2).getStringCellValue());
        }
        var exported = store.list("approver", true);
        upload(editor, all).andExpect(status().isOk()).andExpect(jsonPath("$.imported").value(exported.size()));
        var mine = store.list("editor", false);
        assertEquals(original, mine.subList(exported.size(), mine.size()));
        for (int i = 0; i < exported.size(); i++) {
            var imported = mine.get(exported.size() - 1 - i);
            assertEquals(exported.get(i).title(), imported.title());
            assertEquals("PENDING", imported.status());
            assertEquals(List.of("APPLY"), jdbc.queryForList(
                    "select action from work_audit where request_id = ? and actor = 'editor'", String.class, imported.id()));
        }
        assertEquals("APPROVED", store.list("branch", false).get(0).status());
    }

    @Test
    void requiresCurrentEditorAndCsrfForImport() throws Exception {
        var before = store.list("approver", true);
        var bytes = workbook(sheet -> sheet.getRow(1).getCell(0).setCellValue("정정 신청"));
        mvc.perform(multipart(PATH).file(file(bytes)).session(editor)).andExpect(forwardedUrl("/csrfAccessDenied"));
        upload(approver, bytes).andExpect(status().isForbidden());
        jdbc.update("update authorities set authority = 'ROLE_APPROVER' where user_id = 'editor'");
        try {
            mvc.perform(get(PATH).session(editor)).andExpect(status().isForbidden());
            upload(editor, bytes).andExpect(status().isForbidden());
        } finally {
            jdbc.update("update authorities set authority = 'ROLE_EDITOR' where user_id = 'editor'");
        }
        assertEquals(before, store.list("approver", true));
    }

    @Test
    void malformedWorkbookAndInvalidOrFormulaCellsNeverPartiallyImport() throws Exception {
        var before = store.list("approver", true);
        upload(editor, new byte[] {1, 2, 3}).andExpect(status().isBadRequest());
        upload(editor, workbook(sheet -> sheet.getRow(0).getCell(0).setCellValue("이름")))
                .andExpect(status().isBadRequest());
        upload(editor, workbook(sheet -> sheet.getWorkbook().createSheet())).andExpect(status().isBadRequest());
        upload(editor, workbook(sheet -> sheet.createRow(2).createCell(0).setCellFormula("1+2")))
                .andExpect(status().isBadRequest());
        upload(editor, workbook(sheet -> sheet.createRow(2).createCell(0).setCellValue(42)))
                .andExpect(status().isBadRequest());
        upload(editor, workbook(sheet -> sheet.createRow(3).createCell(0).setCellValue("누락 행 뒤의 신청")))
                .andExpect(status().isBadRequest());
        for (String invalid : List.of("　 ", "신청\n제목", "가".repeat(81))) {
            upload(editor, workbook(sheet -> sheet.createRow(2).createCell(0).setCellValue(invalid)))
                    .andExpect(status().isBadRequest());
        }
        assertEquals(before, store.list("approver", true));
    }

    @Test
    void limitsFileSizeAndRowCountWithoutReturningAPartialExport() throws Exception {
        var before = store.list("approver", true);
        upload(editor, new byte[1024 * 1024 + 1]).andExpect(status().is(413));
        upload(editor, workbook(sheet -> sheet.createRow(501).createCell(0).setCellValue("범위 초과")))
                .andExpect(status().is(413));
        assertEquals(before, store.list("approver", true));
        jdbc.update("insert into work_request (applicant, title) select 'bulk', '일괄 신청' from system_range(1,501)");
        try {
            mvc.perform(get(PATH).session(approver)).andExpect(status().is(413));
            mvc.perform(get(PATH).session(editor)).andExpect(status().isOk());
        } finally {
            jdbc.update("delete from work_request where applicant = 'bulk'");
        }
    }

    @Test
    void databaseRejectingSecondTitleRollsBackFirstRequestAndAudit() throws Exception {
        var before = store.list("approver", true);
        var events = jdbc.queryForObject("select count(*) from work_audit", Long.class);
        var bytes = workbook(sheet -> sheet.createRow(2).createCell(0).setCellValue("반려 대상"));
        jdbc.execute("alter table work_request add constraint reject_title check (title <> '반려 대상')");
        try {
            var failure = assertThrows(ServletException.class, () -> upload(editor, bytes));
            assertInstanceOf(DataIntegrityViolationException.class, failure.getCause());
        } finally {
            jdbc.execute("alter table work_request drop constraint reject_title");
        }
        assertEquals(before, store.list("approver", true));
        assertEquals(events, jdbc.queryForObject("select count(*) from work_audit", Long.class));
    }
}
