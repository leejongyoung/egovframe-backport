package org.egovframe.backport.portal;

import java.io.IOException;
import java.util.ArrayList;
import java.util.List;
import java.util.Map;
import java.util.zip.ZipInputStream;

import jakarta.servlet.http.HttpServletResponse;
import org.apache.poi.ooxml.POIXMLException;
import org.apache.poi.openxml4j.exceptions.OpenXML4JRuntimeException;
import org.apache.poi.ss.usermodel.CellType;
import org.apache.poi.ss.usermodel.Row;
import org.apache.poi.xssf.usermodel.XSSFRelation;
import org.apache.poi.xssf.usermodel.XSSFWorkbook;
import org.egovframe.boot.access.service.EgovAccessService;
import org.springframework.http.HttpHeaders;
import org.springframework.http.HttpStatus;
import org.springframework.http.MediaType;
import org.springframework.security.core.Authentication;
import org.springframework.transaction.PlatformTransactionManager;
import org.springframework.transaction.support.TransactionTemplate;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.multipart.MultipartFile;
import org.springframework.web.server.ResponseStatusException;

@RestController
@RequestMapping("/api/requests.xlsx")
public class SpreadsheetController {
    private static final String XLSX = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet";
    private static final int MAX_ROWS = 500;
    private static final int MAX_BYTES = 1024 * 1024;
    private static final int MAX_EXPANDED_BYTES = 4 * MAX_BYTES;
    private static final int MAX_PARTS = 64;
    private static final String TITLE = "제목";

    private final EgovAccessService access;
    private final WorkStore store;
    private final TransactionTemplate transaction;
    private final WriteWindow window;
    private final PendingQueue pending;

    public SpreadsheetController(EgovAccessService access, WorkStore store, PlatformTransactionManager manager,
                                 WriteWindow window, PendingQueue pending) {
        this.access = access;
        this.store = store;
        this.transaction = new TransactionTemplate(manager);
        this.window = window;
        this.pending = pending;
    }

    @GetMapping
    void download(Authentication actor, HttpServletResponse response) throws Exception {
        boolean approver = PortalController.currentRole(actor, access.getAuthorityUser()).equals("APPROVER");
        var items = store.list(actor.getName(), approver, MAX_ROWS + 1);
        if (items.size() > MAX_ROWS) {
            throw new ResponseStatusException(HttpStatus.valueOf(413));
        }
        try (var workbook = new XSSFWorkbook()) {
            var sheet = workbook.createSheet("업무 신청");
            var header = sheet.createRow(0);
            header.createCell(0).setCellValue(TITLE);
            header.createCell(1).setCellValue("신청자");
            header.createCell(2).setCellValue("상태");
            sheet.setColumnWidth(0, 60 * 256);
            sheet.setColumnWidth(1, 18 * 256);
            sheet.setColumnWidth(2, 14 * 256);
            int index = 1;
            for (var item : items) {
                var row = sheet.createRow(index++);
                // '='로 시작하는 제목도 수식이 아닌 문자열로 기록한다.
                row.createCell(0).setCellValue(item.title());
                row.createCell(1).setCellValue(item.owner());
                row.createCell(2).setCellValue(item.status());
            }
            response.setContentType(XLSX);
            response.setHeader(HttpHeaders.CONTENT_DISPOSITION, "attachment; filename=\"requests.xlsx\"");
            workbook.write(response.getOutputStream());
        }
    }

    @PostMapping(consumes = MediaType.MULTIPART_FORM_DATA_VALUE)
    Map<String, Integer> upload(Authentication actor, @RequestParam("file") List<MultipartFile> files) throws Exception {
        if (!PortalController.currentRole(actor, access.getAuthorityUser()).equals("EDITOR")) {
            throw new ResponseStatusException(HttpStatus.FORBIDDEN);
        }
        if (files.size() != 1 || files.get(0).isEmpty()) {
            throw new ResponseStatusException(HttpStatus.BAD_REQUEST);
        }
        var titles = readTitles(files.get(0));
        if (window.paused()) {
            // 전환 중에는 거부만 하지 않고 행마다 기록한다. 재기동 뒤 기록 순서대로 다시 적용된다.
            for (var title : titles) {
                pending.record(actor.getName(), "APPLY", title, null, null, null, null);
            }
            throw new IllegalStateException("업무 변경이 일시 중단되었습니다.");
        }
        // 검증을 끝낸 뒤에만 DB 연결을 점유한다. 신청과 감사 기록 모두 한 번에 커밋한다.
        transaction.executeWithoutResult(status -> titles.forEach(title -> store.apply(actor.getName(), title)));
        return Map.of("imported", titles.size());
    }

    // 압축 파일의 표기 크기가 아닌 실제 해제된 바이트를 POI 객체 생성 전에 제한한다.
    private static void checkArchive(MultipartFile file) throws IOException {
        if (file.getSize() > MAX_BYTES) {
            throw new ResponseStatusException(HttpStatus.valueOf(413));
        }
        try (var zip = new ZipInputStream(file.getInputStream())) {
            byte[] buffer = new byte[8192];
            int parts = 0;
            int remaining = MAX_EXPANDED_BYTES;
            while (zip.getNextEntry() != null) {
                if (++parts > MAX_PARTS) {
                    throw new ResponseStatusException(HttpStatus.valueOf(413));
                }
                int count;
                while ((count = zip.read(buffer)) != -1) {
                    remaining -= count;
                    if (remaining < 0) {
                        throw new ResponseStatusException(HttpStatus.valueOf(413));
                    }
                }
            }
            if (parts == 0) {
                throw new ResponseStatusException(HttpStatus.BAD_REQUEST);
            }
        }
    }

    private static List<String> readTitles(MultipartFile file) {
        try {
            checkArchive(file);
            try (var input = file.getInputStream(); var workbook = new XSSFWorkbook(input)) {
                if (!XSSFRelation.WORKBOOK.getContentType().equals(workbook.getPackagePart().getContentType())
                        || workbook.getNumberOfSheets() != 1) {
                    throw new ResponseStatusException(HttpStatus.BAD_REQUEST);
                }
                var sheet = workbook.getSheetAt(0);
                int last = sheet.getLastRowNum();
                if (last > MAX_ROWS) {
                    throw new ResponseStatusException(HttpStatus.valueOf(413));
                }
                if (last < 1 || !TITLE.equals(firstColumn(sheet.getRow(0)))) {
                    throw new ResponseStatusException(HttpStatus.BAD_REQUEST);
                }
                var titles = new ArrayList<String>(last);
                for (int i = 1; i <= last; i++) {
                    // 신청자·상태 등 나머지 열은 읽지 않고 로그인한 신청자의 새 신청으로 처리한다.
                    titles.add(PortalController.validTitle(firstColumn(sheet.getRow(i))));
                }
                return titles;
            }
        } catch (IOException | POIXMLException | OpenXML4JRuntimeException | IllegalArgumentException
                | IllegalStateException | IndexOutOfBoundsException malformed) {
            throw new ResponseStatusException(HttpStatus.BAD_REQUEST, null, malformed);
        }
    }

    private static String firstColumn(Row row) {
        var cell = row == null ? null : row.getCell(0);
        if (cell == null || cell.getCellType() != CellType.STRING) {
            throw new ResponseStatusException(HttpStatus.BAD_REQUEST);
        }
        return cell.getStringCellValue();
    }
}
