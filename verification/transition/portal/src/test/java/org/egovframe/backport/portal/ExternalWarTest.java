package org.egovframe.backport.portal;

import java.net.HttpCookie;
import java.net.InetAddress;
import java.net.URI;
import java.net.URL;
import java.net.URLClassLoader;
import java.net.URLEncoder;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.file.Files;
import java.nio.file.Path;
import java.time.Duration;
import java.util.List;
import java.util.Map;
import java.util.UUID;

import com.jayway.jsonpath.JsonPath;
import jakarta.annotation.Resource;
import jakarta.el.ELContext;
import jakarta.servlet.Servlet;
import jakarta.websocket.Endpoint;
import org.apache.catalina.Context;
import org.apache.catalina.LifecycleState;
import org.apache.catalina.connector.Connector;
import org.apache.catalina.core.StandardHost;
import org.apache.catalina.session.StandardManager;
import org.apache.catalina.startup.Tomcat;
import org.apache.coyote.http11.Http11NioProtocol;
import org.apache.tomcat.util.scan.StandardJarScanner;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;

import static java.nio.charset.StandardCharsets.UTF_8;
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertInstanceOf;
import static org.junit.jupiter.api.Assertions.assertNotSame;
import static org.junit.jupiter.api.Assertions.assertSame;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;

class ExternalWarTest {
    private static final String HOST = "127.0.0.1";
    private static final String BOOT = System.getProperty("boot.version");
    private static final Duration TIMEOUT = Duration.ofSeconds(10);

    @TempDir Path base;
    private final String password = UUID.randomUUID().toString();
    private final HttpClient client = HttpClient.newBuilder().proxy(HttpClient.Builder.NO_PROXY)
            .connectTimeout(TIMEOUT).followRedirects(HttpClient.Redirect.NEVER).build();
    private URI root;

    private record Session(String cookie, String csrf) {}

    private static URL source(Class<?> type) {
        return type.getProtectionDomain().getCodeSource().getLocation();
    }

    private static URLClassLoader containerParent() {
        // 부모의 리소스도 컨테이너 JAR로 한정한다. Servlet API는 Tomcat과 같은 클래스 객체여야 한다.
        URL[] jars = {source(Tomcat.class), source(ELContext.class), source(Endpoint.class), source(Resource.class)};
        return new URLClassLoader(jars, ClassLoader.getPlatformClassLoader()) {
            @Override
            protected Class<?> findClass(String name) throws ClassNotFoundException {
                if (findResource(name.replace('.', '/') + ".class") == null) {
                    throw new ClassNotFoundException(name);
                }
                return Tomcat.class.getClassLoader().loadClass(name);
            }
        };
    }

    private Context deploy(Tomcat server, String war) throws Exception {
        Context app = server.addWebapp("", war);
        // WEB-INF/lib의 SpringServletContainerInitializer는 발견하되 Surefire 클래스 경로는 스캔하지 않는다.
        ((StandardJarScanner) app.getJarScanner()).setScanClassPath(false);
        app.addParameter("portal.demoPassword", password);
        app.start();
        assertEquals(LifecycleState.STARTED, app.getState());
        ((StandardManager) app.getManager()).setPathname(null);

        var servlet = app.getServletContext();
        boolean baseline = BOOT.equals("3.5.16");
        assertEquals(baseline ? "Apache Tomcat/10.1.55" : "Apache Tomcat/11.0.30", servlet.getServerInfo());
        assertEquals(6, servlet.getMajorVersion());
        assertEquals(baseline ? 0 : 1, servlet.getMinorVersion());
        assertFalse(servlet.getResourcePaths("/WEB-INF/lib/").stream().anyMatch(path ->
                path.startsWith("/WEB-INF/lib/tomcat-embed-") || path.startsWith("/WEB-INF/lib/jakarta.servlet-api-")),
                "WAR가 컨테이너 구현 또는 Servlet API를 중복 포함합니다.");
        // 부모 우선 로딩 때문에 숨은 중복 API도 WAR의 실제 클래스 경로에서 검사한다.
        assertFalse(app.getResources().getClassLoaderResource("/jakarta/servlet/Servlet.class").exists());
        ClassLoader loader = app.getLoader().getClassLoader();
        Class<?> servletApi = loader.loadClass(Servlet.class.getName());
        assertSame(Servlet.class, servletApi);
        assertEquals(source(Tomcat.class), source(servletApi));
        assertSame(loader, loader.loadClass(PortalApplication.class.getName()).getClassLoader());
        assertSame(loader, loader.loadClass("org.springframework.boot.SpringApplication").getClassLoader());
        assertThrows(ClassNotFoundException.class, () -> loader.loadClass(getClass().getName()));
        return app;
    }

    @Test
    void packagedPortalRequiresFreshSessionAfterRedeploy() throws Exception {
        String war = Path.of(System.getProperty("war.file")).toRealPath().toString();
        try (var parent = containerParent()) {
            var server = new Tomcat();
            server.setBaseDir(base.toString());
            server.setAddDefaultWebXmlToWebapp(false);
            var host = (StandardHost) server.getHost();
            host.setAppBase(Files.createDirectory(base.resolve("webapps")).toString());
            host.setParentClassLoader(parent);
            // 임시 appBase에 Tomcat이 직접 풀어 중첩 JAR을 클래스마다 다시 읽지 않는다.
            host.setUnpackWARs(true);
            host.setStartChildren(false); // 두 배포 모두 초기화 매개변수를 설정한 뒤 직접 시작한다.
            var protocol = new Http11NioProtocol();
            protocol.setAddress(InetAddress.getByName(HOST));
            var connector = new Connector(protocol);
            connector.setPort(0);
            server.setConnector(connector);
            try {
                server.start();
                root = URI.create("http://" + HOST + ":" + connector.getLocalPort() + "/");
                Context first = deploy(server, war);
                ClassLoader previous = first.getLoader().getClassLoader();
                Session previousEditor = login("editor", "EDITOR");
                Session previousApprover = login("approver", "APPROVER");
                applyAndApprove(previousEditor, previousApprover, "최초 배포 신청", "first");
                host.removeChild(first);
                assertEquals(LifecycleState.DESTROYED, first.getState());
                request("public/csrf", previousEditor.cookie(), null, 404);

                Context second = deploy(server, war);
                assertNotSame(previous, second.getLoader().getClassLoader());
                requireLogin(previousEditor);
                requireLogin(previousApprover);
                String title = "재배포 후 신청";
                String form = application(title, "second") + "&" + previousEditor.csrf();
                var expired = request("api/apply", previousEditor.cookie(), form, 302);
                assertEquals(root.resolve("public/login.html"),
                        root.resolve(expired.headers().firstValue("Location").orElseThrow()));

                Session editor = login("editor", "EDITOR");
                Session approver = login("approver", "APPROVER");
                assertFalse(previousEditor.cookie().equals(editor.cookie()));
                assertFalse(previousApprover.cookie().equals(approver.cookie()));
                // 새 인증 쿠키에 이전 배포의 토큰을 붙여도 같은 신청 키를 소비하면 안 된다.
                request("api/apply", editor.cookie(), form, 403);
                applyAndApprove(editor, approver, title, "second");
            } finally {
                try {
                    server.stop();
                } finally {
                    server.destroy();
                }
            }
            assertEquals(LifecycleState.DESTROYED, connector.getState());
        }
    }

    private void requireLogin(Session previous) throws Exception {
        var anonymous = request("api/me", previous.cookie(), null, 302);
        assertEquals(root.resolve("public/login.html"),
                root.resolve(anonymous.headers().firstValue("Location").orElseThrow()),
                "이전 배포의 세션으로 접근하면 로그인 화면으로 이동해야 합니다.");
    }

    private String csrfField(HttpResponse<String> response) {
        String token = JsonPath.read(response.body(), "$.token");
        assertFalse(token.isBlank());
        return "_csrf=" + URLEncoder.encode(token, UTF_8);
    }

    private Session login(String username, String role) throws Exception {
        var csrf = request("public/csrf", null, null, 200);
        String anonymous = sessionCookie(csrf);
        String beforeLogin = csrfField(csrf);
        String form = "username=" + username + "&password=" + password + "&" + beforeLogin;
        String session = sessionCookie(request("loginProcess", anonymous, form, 302));
        assertFalse(anonymous.equals(session), "로그인 후 세션 ID가 바뀌지 않았습니다.");
        // 로그인 전 토큰으로 보낸 로그아웃은 거절되고 인증 상태가 유지되어야 한다.
        request("logout", session, beforeLogin, 403);
        var me = request("api/me", session, null, 200);
        assertEquals(Map.of("username", username, "role", role, "boot", BOOT), JsonPath.read(me.body(), "$"));
        return new Session(session, csrfField(request("public/csrf", session, null, 200)));
    }

    private String application(String title, String key) {
        return "title=" + URLEncoder.encode(title, UTF_8) + "&requestKey=" + key;
    }

    private void applyAndApprove(Session editor, Session approver, String title, String key) throws Exception {
        String form = application(title, key) + "&" + editor.csrf();
        var created = request("api/apply", editor.cookie(), form, 201);
        Map<String, Object> item = JsonPath.read(created.body(), "$");
        Number id = assertInstanceOf(Number.class, item.get("id"));
        var pending = Map.of("id", id, "title", title, "owner", "editor", "status", "PENDING");
        assertEquals(pending, item);
        request("api/apply", editor.cookie(), form, 409);
        List<?> inbox = JsonPath.read(request("api/requests", approver.cookie(), null, 200).body(), "$");
        assertTrue(inbox.contains(pending));

        String approval = "id=" + id + "&" + approver.csrf();
        var result = request("api/approve", approver.cookie(), approval, 200);
        var approved = Map.of("id", id, "title", title, "owner", "editor", "status", "APPROVED");
        assertEquals(approved, JsonPath.read(result.body(), "$"));
        request("api/approve", approver.cookie(), approval, 409);
        List<?> mine = JsonPath.read(request("api/requests", editor.cookie(), null, 200).body(), "$");
        assertTrue(mine.contains(approved));
        var audit = request("api/requests/" + id + "/audit", editor.cookie(), null, 200);
        assertEquals(List.of("APPLY", "APPROVE"), JsonPath.read(audit.body(), "$[*].action"));
        assertEquals(List.of("editor", "approver"), JsonPath.read(audit.body(), "$[*].actor"));
    }

    private String sessionCookie(HttpResponse<String> response) {
        HttpCookie cookie = response.headers().allValues("Set-Cookie").stream()
                .flatMap(value -> HttpCookie.parse(value).stream())
                .filter(value -> value.getName().equals("JSESSIONID")).findFirst().orElseThrow();
        assertEquals("/", cookie.getPath());
        assertFalse(cookie.getValue().isBlank());
        return cookie.getName() + "=" + cookie.getValue();
    }

    private HttpResponse<String> request(String path, String session, String form, int expected) throws Exception {
        var builder = HttpRequest.newBuilder(root.resolve(path)).timeout(TIMEOUT);
        if (session != null) {
            builder.header("Cookie", session);
        }
        if (form != null) {
            builder.header("Content-Type", "application/x-www-form-urlencoded;charset=UTF-8")
                    .POST(HttpRequest.BodyPublishers.ofString(form));
        }
        var response = client.send(builder.build(), HttpResponse.BodyHandlers.ofString(UTF_8));
        assertEquals(expected, response.statusCode(), path);
        return response;
    }
}
