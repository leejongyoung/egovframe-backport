package org.egovframe.backport.portal;

import java.time.LocalDateTime;
import java.util.Map;
import java.util.stream.Collectors;

import egovframework.com.sym.api.CmmnDetailCodeItem;
import egovframework.com.sym.api.EgovCmmnDetailCodeLookupService;
import egovframework.com.sym.ccm.cde.repository.EgovCmmnDetailCodeManageRepository;
import org.egovframe.boot.access.service.EgovAccessService;
import org.springframework.context.annotation.Profile;
import org.springframework.http.HttpStatus;
import org.springframework.security.core.Authentication;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.server.ResponseStatusException;

@RestController
@Profile("managed")
@RequestMapping("/api/codes")
class StatusCodes {
    private static final String GROUP = "WORK_STATUS";
    private final EgovAccessService access;
    private final EgovCmmnDetailCodeLookupService lookup;
    private final EgovCmmnDetailCodeManageRepository repository;
    private final WriteWindow window;

    StatusCodes(EgovAccessService access, EgovCmmnDetailCodeLookupService lookup,
                EgovCmmnDetailCodeManageRepository repository, WriteWindow window) {
        this.access = access;
        this.lookup = lookup;
        this.repository = repository;
        this.window = window;
    }

    record Labels(Map<String, String> names, boolean editable) {}

    @GetMapping
    @Transactional(readOnly = true)
    public Labels list(Authentication actor) throws Exception {
        boolean approver = PortalController.currentRole(actor, access.getAuthorityUser()).equals("APPROVER");
        var names = lookup.list(GROUP).stream().collect(Collectors.toMap(
                CmmnDetailCodeItem::code, CmmnDetailCodeItem::codeNm));
        return new Labels(names, approver && !window.paused());
    }

    @PostMapping
    @Transactional
    public Labels rename(Authentication actor, @RequestParam String pending, @RequestParam String approved)
            throws Exception {
        if (!PortalController.currentRole(actor, access.getAuthorityUser()).equals("APPROVER")) {
            throw new ResponseStatusException(HttpStatus.FORBIDDEN);
        }
        window.requireOpen();
        var names = Map.of("PENDING", pending.strip(), "APPROVED", approved.strip());
        if (names.get("PENDING").equals(names.get("APPROVED")) || names.values().stream().anyMatch(
                name -> name.isBlank() || name.length() > 20 || name.chars().anyMatch(Character::isISOControl))) {
            throw new ResponseStatusException(HttpStatus.BAD_REQUEST);
        }
        var now = LocalDateTime.now();
        for (var entry : names.entrySet()) {
            var item = repository.findByCmmnDetailCodeId_CodeIdAndCmmnDetailCodeId_Code(GROUP, entry.getKey())
                    .filter(row -> "Y".equals(row.getUseAt()))
                    .orElseThrow(() -> new ResponseStatusException(HttpStatus.CONFLICT));
            item.setCodeNm(entry.getValue());
            item.setLastUpdusrId(actor.getName());
            item.setLastUpdtPnttm(now);
        }
        return new Labels(names, true);
    }
}
