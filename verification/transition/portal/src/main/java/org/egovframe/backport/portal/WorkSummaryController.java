package org.egovframe.backport.portal;

import org.egovframe.boot.access.service.EgovAccessService;
import org.springframework.http.HttpStatus;
import org.springframework.security.core.Authentication;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.server.ResponseStatusException;

@RestController
public class WorkSummaryController {
    private final EgovAccessService access;
    private final WorkSummary summary;

    public WorkSummaryController(EgovAccessService access, WorkSummary summary) {
        this.access = access;
        this.summary = summary;
    }

    @PostMapping("/api/summary")
    WorkSummary.Report refresh(Authentication actor) throws Exception {
        if (!PortalController.currentRole(actor, access.getAuthorityUser()).equals("APPROVER")) {
            throw new ResponseStatusException(HttpStatus.FORBIDDEN);
        }
        return summary.refresh();
    }
}
