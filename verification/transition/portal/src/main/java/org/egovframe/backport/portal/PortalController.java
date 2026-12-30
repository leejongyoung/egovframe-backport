package org.egovframe.backport.portal;

import java.util.Comparator;
import java.util.List;
import java.util.Map;

import org.egovframe.backport.portal.WorkStore.Item;
import org.egovframe.boot.access.service.EgovAccessService;
import org.springframework.dao.DuplicateKeyException;
import org.springframework.http.HttpStatus;
import org.springframework.security.core.Authentication;
import org.springframework.util.MultiValueMap;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.ResponseStatus;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.server.ResponseStatusException;

@RestController
@RequestMapping("/api")
public class PortalController {
    public record User(String username, String role) {}
    public record Notice(String title, String date, String category, String body) {}

    private static final Map<String, String> ROLES = Map.of("ROLE_EDITOR", "EDITOR", "ROLE_APPROVER", "APPROVER");
    private static final List<String> EDITOR_MENU = List.of("home", "board", "requests");
    private static final List<String> APPROVER_MENU = List.of("home", "board", "requests", "users");
    private static final List<Notice> NOTICES = List.of(
            new Notice("연말 민원실 운영 시간 안내", "2026-12-28", "공지",
                    "12월 31일에도 오후 6시까지 창구를 운영합니다. 무인 발급기 이용 시간은 설치 장소별로 확인해 주세요."),
            new Notice("겨울철 제설함 위치 안내도 현행화", "2026-12-23", "업무 안내",
                    "담당 구역의 제설함 위치를 확인하고, 이전하거나 새로 설치한 곳은 주소와 함께 변경을 신청해 주세요."),
            new Notice("주민센터 강좌 신청서 양식 변경", "2026-12-18", "자료실",
                    "1월 개강 강좌부터는 수강 희망 시간대를 두 개까지 선택할 수 있도록 바뀐 신청서를 사용해 주세요."));

    private final EgovAccessService access;
    private final WorkStore store;
    private final WriteWindow window;

    public PortalController(EgovAccessService access, WorkStore store, WriteWindow window) {
        this.access = access;
        this.store = store;
        this.window = window;
    }


    // 로그인 후 권한이 회수되거나 바뀌었다면 이전 세션으로 메뉴와 업무를 이용할 수 없다.
    static String currentRole(Authentication actor, List<Map<String, Object>> rows) {
        if (actor == null || !actor.isAuthenticated()) {
            throw new ResponseStatusException(HttpStatus.FORBIDDEN);
        }
        String role = null;
        for (var row : rows) {
            if (!actor.getName().equals(row.get("userid"))) {
                continue;
            }
            String authority = (String) row.get("authority");
            if (role != null || !ROLES.containsKey(authority)
                    || actor.getAuthorities().stream().noneMatch(a -> authority.equals(a.getAuthority()))) {
                throw new ResponseStatusException(HttpStatus.FORBIDDEN);
            }
            role = ROLES.get(authority);
        }
        if (role == null) {
            throw new ResponseStatusException(HttpStatus.FORBIDDEN);
        }
        return role;
    }

    @GetMapping("/menu")
    List<String> menu(Authentication actor) throws Exception {
        return currentRole(actor, access.getAuthorityUser()).equals("APPROVER") ? APPROVER_MENU : EDITOR_MENU;
    }

    @GetMapping("/board")
    List<Notice> board(Authentication actor) throws Exception {
        currentRole(actor, access.getAuthorityUser());
        return NOTICES;
    }

    @GetMapping("/users")
    List<User> users(Authentication actor) throws Exception {
        var rows = access.getAuthorityUser();
        if (!currentRole(actor, rows).equals("APPROVER")) {
            throw new ResponseStatusException(HttpStatus.FORBIDDEN);
        }
        return rows.stream().filter(row -> ROLES.containsKey(row.get("authority")))
                .map(row -> new User((String) row.get("userid"), ROLES.get(row.get("authority"))))
                .sorted(Comparator.comparing(User::username)).toList();
    }

    @GetMapping("/requests")
    List<Item> requests(Authentication actor) throws Exception {
        boolean approver = currentRole(actor, access.getAuthorityUser()).equals("APPROVER");
        return store.list(actor.getName(), approver);
    }

    // 쿼리와 폼에 같은 필드가 두 번 들어오더라도 한 값으로 합쳐서 처리하지 않는다.
    private static String parameter(MultiValueMap<String, String> form, String name) {
        var values = form.get(name);
        if (values == null || values.size() != 1) {
            throw new ResponseStatusException(HttpStatus.BAD_REQUEST);
        }
        return values.get(0);
    }

    static String validTitle(String input) {
        String title = input.strip();
        if (title.isEmpty() || title.length() > 80 || title.chars().allMatch(Character::isSpaceChar)
                || title.chars().anyMatch(Character::isISOControl)) {
            throw new ResponseStatusException(HttpStatus.BAD_REQUEST);
        }
        return title;
    }

    @PostMapping("/apply")
    @ResponseStatus(HttpStatus.CREATED)
    Item apply(Authentication actor, @RequestParam MultiValueMap<String, String> form) throws Exception {
        if (!currentRole(actor, access.getAuthorityUser()).equals("EDITOR")) {
            throw new ResponseStatusException(HttpStatus.FORBIDDEN);
        }
        String title = validTitle(parameter(form, "title"));
        String key = form.containsKey("requestKey") ? parameter(form, "requestKey") : null;
        if (key == null) {
            return store.apply(actor.getName(), title);
        }
        if (!key.matches("[A-Za-z0-9_-]{1,64}")) {
            throw new ResponseStatusException(HttpStatus.BAD_REQUEST);
        }
        try {
            return store.apply(actor.getName(), title, key);
        } catch (DuplicateKeyException duplicate) {
            throw new ResponseStatusException(HttpStatus.CONFLICT);
        }
    }

    @PostMapping("/approve")
    Item approve(Authentication actor, @RequestParam MultiValueMap<String, String> form) throws Exception {
        if (!currentRole(actor, access.getAuthorityUser()).equals("APPROVER")) {
            throw new ResponseStatusException(HttpStatus.FORBIDDEN);
        }
        long id;
        try {
            id = Long.parseLong(parameter(form, "id"));
        } catch (NumberFormatException invalid) {
            throw new ResponseStatusException(HttpStatus.BAD_REQUEST);
        }
        if (id <= 0) {
            throw new ResponseStatusException(HttpStatus.BAD_REQUEST);
        }
        try {
            return store.approve(id, actor.getName());
        } catch (IllegalStateException conflict) {
            // 전환 중 쓰기는 대기 기록을 남기고 같은 예외를 던진다. 재기동 뒤 재적용된다.
            if (window.paused()) {
                throw conflict;
            }
            throw new ResponseStatusException(HttpStatus.CONFLICT);
        }
    }
}
