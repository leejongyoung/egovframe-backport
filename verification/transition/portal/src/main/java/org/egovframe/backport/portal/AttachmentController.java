package org.egovframe.backport.portal;

import java.util.regex.Pattern;

import org.egovframe.boot.access.service.EgovAccessService;
import org.springframework.dao.DuplicateKeyException;
import org.springframework.http.CacheControl;
import org.springframework.http.ContentDisposition;
import org.springframework.http.HttpHeaders;
import org.springframework.http.HttpStatus;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.security.core.Authentication;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.util.MultiValueMap;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.ResponseStatus;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.multipart.MultipartFile;
import org.springframework.web.server.ResponseStatusException;

import static java.nio.charset.StandardCharsets.UTF_8;

@RestController
@RequestMapping("/api/requests/{id}/attachment")
public class AttachmentController {
    private static final int MAX_BYTES = 1024 * 1024;
    private static final Pattern FILENAME = Pattern.compile("[\\p{L}\\p{N}_()-][\\p{L}\\p{N}\\p{M}_. ()+-]*");
    private static final Pattern DEVICE = Pattern.compile("(?i)(con|prn|aux|nul|com[1-9¹²³]|lpt[1-9¹²³]) *(\\..*)?");
    private final EgovAccessService access;
    private final JdbcTemplate jdbc;
    private final WriteWindow window;
    private final PendingQueue pending;

    public AttachmentController(EgovAccessService access, JdbcTemplate jdbc, WriteWindow window, PendingQueue pending) {
        this.access = access;
        this.jdbc = jdbc;
        this.window = window;
        this.pending = pending;
    }

    // 승인 UPDATE와 같은 신청 행을 잠근 상태에서 대기 여부를 확인하고 첨부·감사 기록까지 마친다.
    private void requireOwner(long id, String username, boolean uploading) {
        String sql = "select applicant, status from work_request where id = ?" + (uploading ? " for update" : "");
        jdbc.query(sql, row -> {
            if (!row.next()) {
                throw new ResponseStatusException(HttpStatus.NOT_FOUND);
            }
            if (!username.equals(row.getString("applicant"))) {
                throw new ResponseStatusException(HttpStatus.FORBIDDEN);
            }
            if (uploading && !"PENDING".equals(row.getString("status"))) {
                throw new ResponseStatusException(HttpStatus.CONFLICT);
            }
            return null;
        }, id);
    }

    @PostMapping(consumes = MediaType.MULTIPART_FORM_DATA_VALUE)
    @ResponseStatus(HttpStatus.CREATED)
    @Transactional
    public void upload(Authentication actor, @PathVariable long id,
                       @RequestParam MultiValueMap<String, MultipartFile> files) throws Exception {
        if (!PortalController.currentRole(actor, access.getAuthorityUser()).equals("EDITOR")) {
            throw new ResponseStatusException(HttpStatus.FORBIDDEN);
        }
        if (window.paused()) {
            var parts = files.get("file");
            if (files.size() != 1 || parts == null || parts.size() != 1) {
                throw new ResponseStatusException(HttpStatus.BAD_REQUEST);
            }
            var file = parts.get(0);
            if (file.getSize() > MAX_BYTES) {
                throw new ResponseStatusException(HttpStatus.valueOf(413));
            }
            String name = file.getOriginalFilename();
            if (file.isEmpty() || name == null || name.length() > 150 || !FILENAME.matcher(name).matches()
                    || name.endsWith(".") || name.endsWith(" ") || DEVICE.matcher(name).matches()) {
                throw new ResponseStatusException(HttpStatus.BAD_REQUEST);
            }
            requireOwner(id, actor.getName(), true);
            // 전환 중에는 거부만 하지 않고 기록한다. 재기동 뒤 기록 순서대로 다시 적용된다.
            pending.record(actor.getName(), "ATTACH", null, null, id, name, file.getBytes());
            throw new IllegalStateException("업무 변경이 일시 중단되었습니다.");
        }
        var parts = files.get("file");
        if (files.size() != 1 || parts == null || parts.size() != 1) {
            throw new ResponseStatusException(HttpStatus.BAD_REQUEST);
        }
        var file = parts.get(0);
        if (file.getSize() > MAX_BYTES) {
            throw new ResponseStatusException(HttpStatus.valueOf(413));
        }
        String name = file.getOriginalFilename();
        if (file.isEmpty() || name == null || name.length() > 150 || !FILENAME.matcher(name).matches()
                || name.endsWith(".") || name.endsWith(" ") || DEVICE.matcher(name).matches()) {
            throw new ResponseStatusException(HttpStatus.BAD_REQUEST);
        }
        requireOwner(id, actor.getName(), true);
        try {
            jdbc.update("insert into work_attachment (request_id, filename, content) values (?, ?, ?)",
                    id, name, file.getBytes());
        } catch (DuplicateKeyException duplicate) {
            throw new ResponseStatusException(HttpStatus.CONFLICT);
        }
        WorkAudit.record(jdbc, window, id, actor.getName(), "ATTACH");
    }

    @GetMapping
    @Transactional(readOnly = true)
    public ResponseEntity<byte[]> download(Authentication actor, @PathVariable long id) throws Exception {
        if (!PortalController.currentRole(actor, access.getAuthorityUser()).equals("APPROVER")) {
            requireOwner(id, actor.getName(), false);
        }
        return jdbc.query("select filename, content from work_attachment where request_id = ?", row -> {
            if (!row.next()) {
                throw new ResponseStatusException(HttpStatus.NOT_FOUND);
            }
            var disposition = ContentDisposition.attachment().filename(row.getString("filename"), UTF_8).build();
            return ResponseEntity.ok().cacheControl(CacheControl.noStore())
                    .contentType(MediaType.APPLICATION_OCTET_STREAM)
                    .header(HttpHeaders.CONTENT_DISPOSITION, disposition.toString())
                    .header("X-Content-Type-Options", "nosniff")
                    .body(row.getBytes("content"));
        }, id);
    }
}
