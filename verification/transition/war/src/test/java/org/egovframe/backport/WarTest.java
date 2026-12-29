package org.egovframe.backport;

import java.net.HttpCookie;
import java.net.InetAddress;
import java.net.URI;
import java.net.URLEncoder;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.file.FileSystem;
import java.nio.file.FileSystems;
import java.nio.file.Files;
import java.nio.file.Path;
import java.time.Duration;
import java.util.concurrent.TimeUnit;

import org.apache.catalina.Context;
import org.apache.catalina.LifecycleState;
import org.apache.catalina.connector.Connector;
import org.apache.catalina.core.StandardHost;
import org.apache.catalina.session.StandardManager;
import org.apache.catalina.startup.Tomcat;
import org.apache.coyote.http11.Http11NioProtocol;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;

import static java.nio.charset.StandardCharsets.UTF_8;
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertNotSame;
import static org.junit.jupiter.api.Assertions.assertSame;
import static org.junit.jupiter.api.Assertions.assertTrue;

class WarTest {
    private static final String HOST = "127.0.0.1";
    private static final Duration TIMEOUT = Duration.ofSeconds(5);

    private static final Path WAR = Path.of(System.getProperty("war.file"));
    private static final String BOOT = System.getProperty("boot.version");
    private static final String TOMCAT = switch (BOOT) {
        case "4.1.3" -> "11.0.27";
        case "4.1.4" -> "11.0.30";
        default -> throw new IllegalArgumentException("boot.version=" + BOOT);
    };
    private static final HttpClient CLIENT = HttpClient.newBuilder().proxy(HttpClient.Builder.NO_PROXY)
            .connectTimeout(TIMEOUT).followRedirects(HttpClient.Redirect.NEVER).build();

    private Tomcat tomcat;
    private URI root;

    @Test
    void packagedServletMatchesBuild() throws Exception {
        String servlet = "org/egovframe/backport/VisitServlet.class";
        try (FileSystem archive = FileSystems.newFileSystem(WAR)) {
            Path web = archive.getPath("/WEB-INF");
            assertEquals(-1, Files.mismatch(Path.of("src/main/webapp/WEB-INF/web.xml"), web.resolve("web.xml")));
            assertEquals(-1, Files.mismatch(WAR.resolveSibling("classes").resolve(servlet),
                    web.resolve("classes").resolve(servlet)));
            try (var files = Files.walk(web)) {
                assertFalse(files.filter(Files::isRegularFile).anyMatch(path ->
                        path.startsWith(web.resolve("lib")) || path.startsWith(web.resolve("classes/jakarta/servlet"))
                        || path.startsWith(web.resolve("classes/javax/servlet"))),
                        "WAR must use the container's Servlet API");
            }
        }
    }

    private Context start(Path base) throws Exception {
        tomcat = new Tomcat();
        tomcat.setBaseDir(base.toString());
        tomcat.setAddDefaultWebXmlToWebapp(false);
        tomcat.getHost().setAppBase(Files.createDirectory(base.resolve("webapps")).toString());
        ((StandardHost) tomcat.getHost()).setUnpackWARs(false);
        Http11NioProtocol protocol = new Http11NioProtocol();
        protocol.setAddress(InetAddress.getByName(HOST));
        Connector connector = new Connector(protocol);
        connector.setPort(0);
        tomcat.setConnector(connector);
        Context context = tomcat.addWebapp("/war", WAR.toRealPath().toString());
        tomcat.start();
        assertTrue(connector.getLocalPort() > 0);
        root = URI.create("http://" + HOST + ":" + connector.getLocalPort() + "/war/");
        return context;
    }

    @AfterEach
    void stop() throws Exception {
        if (tomcat != null) {
            Connector connector = tomcat.getConnector();
            try {
                tomcat.stop();
            } finally {
                tomcat.destroy();
            }
            assertEquals(LifecycleState.DESTROYED, connector.getState());
        }
    }

    private ClassLoader checkDeployment(Context context) throws Exception {
        assertTrue(context.getState().isAvailable());
        // 시험 JVM의 target/classes가 아니라 WAR에서 읽은 서블릿이어야 한다.
        ClassLoader loader = context.getLoader().getClassLoader();
        assertSame(loader, loader.loadClass("org.egovframe.backport.VisitServlet").getClassLoader());
        assertEquals(6, context.getServletContext().getMajorVersion());
        assertEquals(1, context.getServletContext().getMinorVersion());
        assertEquals(6, context.getServletContext().getEffectiveMajorVersion());
        assertEquals(1, context.getServletContext().getEffectiveMinorVersion());
        return loader;
    }

    private HttpResponse<String> visit(HttpRequest request, String area) throws Exception {
        HttpResponse<String> response = CLIENT.send(request, HttpResponse.BodyHandlers.ofString(UTF_8));
        assertEquals(200, response.statusCode());
        assertEquals("text/plain;charset=UTF-8", response.headers().firstValue("Content-Type").orElseThrow());
        assertEquals("Apache Tomcat/" + TOMCAT + " | Servlet 6.1 | /war/visit: " + area + "\n", response.body());
        return response;
    }

    private void notFound(String path) throws Exception {
        HttpRequest missing = HttpRequest.newBuilder(root.resolve(path)).timeout(TIMEOUT).build();
        assertEquals(404, CLIENT.send(missing, HttpResponse.BodyHandlers.discarding()).statusCode());
    }

    @Test
    void packagedServletRespondsOnLoopback(@TempDir Path base) throws Exception {
        checkDeployment(start(base));
        HttpRequest request = HttpRequest.newBuilder(root.resolve("visit?area=" + URLEncoder.encode("서울", UTF_8)))
                .timeout(TIMEOUT).build();
        HttpResponse<String> response = visit(request, "서울");
        notFound("missing");
        System.out.printf("EGOV_WAR_HTTP BOM=%s GET %s -> 200 %sGET /war/missing -> 404%n",
                BOOT, request.uri(), response.body());
        int preview = Integer.parseInt(System.getProperty("war.previewSeconds", "0"));
        if (preview > 0) {
            System.out.println("브라우저 확인 시간(초): " + preview);
            TimeUnit.SECONDS.sleep(preview);
        }
    }

    private HttpResponse<String> post(String cookie, int visits) throws Exception {
        String area = "서울 + 부산&지역=%2B";
        HttpRequest.Builder request = HttpRequest.newBuilder(root.resolve("visit")).timeout(TIMEOUT)
                .header("Content-Type", "application/x-www-form-urlencoded")
                .POST(HttpRequest.BodyPublishers.ofString("area=" + URLEncoder.encode(area, UTF_8)));
        if (cookie != null) {
            request.header("Cookie", cookie);
        }
        HttpResponse<String> response = visit(request.build(), area);
        assertEquals(Integer.toString(visits), response.headers().firstValue("X-Visit-Count").orElseThrow());
        return response;
    }

    private String sessionCookie(HttpResponse<String> response) {
        HttpCookie cookie = HttpCookie.parse(response.headers().firstValue("Set-Cookie").orElseThrow()).get(0);
        assertEquals("JSESSIONID", cookie.getName());
        assertEquals("/war", cookie.getPath());
        assertFalse(cookie.getValue().isBlank());
        return cookie.getName() + "=" + cookie.getValue();
    }

    @Test
    void redeployStartsWithFreshSessions(@TempDir Path base) throws Exception {
        Context first = start(base);
        ClassLoader previous = checkDeployment(first);
        // 세션 저장소 없이 같은 서버·포트에서 웹 앱만 교체한다.
        ((StandardManager) first.getManager()).setPathname(null);
        String before = sessionCookie(post(null, 1));
        post(before, 2);
        tomcat.getHost().removeChild(first);
        assertEquals(LifecycleState.DESTROYED, first.getState());
        notFound("visit");

        Context second = tomcat.addWebapp("/war", WAR.toRealPath().toString());
        assertNotSame(previous, checkDeployment(second));
        String after = sessionCookie(post(before, 1));
        assertFalse(before.equals(after), "이전 세션 쿠키가 재사용되었습니다.");
        post(after, 2);
    }
}
