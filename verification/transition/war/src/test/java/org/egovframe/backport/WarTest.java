package org.egovframe.backport;

import java.net.InetAddress;
import java.net.URI;
import java.net.URLEncoder;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.file.Files;
import java.nio.file.Path;
import java.time.Duration;
import java.util.concurrent.TimeUnit;
import java.util.zip.ZipFile;

import org.apache.catalina.Context;
import org.apache.catalina.connector.Connector;
import org.apache.catalina.core.StandardHost;
import org.apache.catalina.startup.Tomcat;
import org.apache.coyote.http11.Http11NioProtocol;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;

import static java.nio.charset.StandardCharsets.UTF_8;
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertSame;
import static org.junit.jupiter.api.Assertions.assertTrue;

class WarTest {
    private static final String HOST = "127.0.0.1";
    private static final Duration TIMEOUT = Duration.ofSeconds(5);

    @Test
    void packagedServletRespondsOnLoopback(@TempDir Path base) throws Exception {
        String boot = System.getProperty("boot.version");
        String expectedTomcat = switch (boot) {
            case "4.1.3" -> "11.0.27";
            case "4.1.4" -> "11.0.30";
            default -> throw new IllegalArgumentException("boot.version=" + boot);
        };
        Path war = Path.of(System.getProperty("war.file")).toRealPath();
        try (ZipFile archive = new ZipFile(war.toFile())) {
            assertTrue(archive.stream().noneMatch(entry -> !entry.isDirectory()
                    && entry.getName().startsWith("WEB-INF/lib/")), "WAR must use the container's Servlet API");
        }

        Tomcat tomcat = new Tomcat();
        tomcat.setBaseDir(base.toString());
        tomcat.setAddDefaultWebXmlToWebapp(false);
        tomcat.getHost().setAppBase(Files.createDirectory(base.resolve("webapps")).toString());
        ((StandardHost) tomcat.getHost()).setUnpackWARs(false);
        Http11NioProtocol protocol = new Http11NioProtocol();
        protocol.setAddress(InetAddress.getByName(HOST));
        Connector connector = new Connector(protocol);
        connector.setPort(0);
        tomcat.setConnector(connector);
        Context context = tomcat.addWebapp("/war", war.toString());
        try {
            tomcat.start();
            assertTrue(context.getState().isAvailable());
            assertTrue(connector.getLocalPort() > 0);
            // 시험 JVM의 target/classes가 아니라 WAR에서 읽은 서블릿이어야 한다.
            ClassLoader loader = context.getLoader().getClassLoader();
            assertSame(loader, loader.loadClass("org.egovframe.backport.VisitServlet").getClassLoader());
            assertEquals(6, context.getServletContext().getMajorVersion());
            assertEquals(1, context.getServletContext().getMinorVersion());

            String root = "http://" + HOST + ":" + connector.getLocalPort() + "/war/";
            HttpClient client = HttpClient.newBuilder().proxy(HttpClient.Builder.NO_PROXY)
                    .connectTimeout(TIMEOUT).followRedirects(HttpClient.Redirect.NEVER).build();
            HttpRequest visit = HttpRequest.newBuilder(URI.create(root + "visit?area=" + URLEncoder.encode("서울", UTF_8)))
                    .timeout(TIMEOUT).build();
            HttpResponse<String> response = client.send(visit, HttpResponse.BodyHandlers.ofString(UTF_8));
            assertEquals(200, response.statusCode());
            assertEquals("text/plain;charset=UTF-8", response.headers().firstValue("Content-Type").orElseThrow());
            assertEquals("Apache Tomcat/" + expectedTomcat + " | Servlet 6.1 | /war/visit: 서울\n", response.body());
            HttpRequest missing = HttpRequest.newBuilder(URI.create(root + "missing")).timeout(TIMEOUT).build();
            assertEquals(404, client.send(missing, HttpResponse.BodyHandlers.discarding()).statusCode());
            System.out.printf("EGOV_WAR_HTTP BOM=%s GET %s -> 200 %sGET /war/missing -> 404%n",
                    boot, visit.uri(), response.body());
            int preview = Integer.parseInt(System.getProperty("war.previewSeconds", "0"));
            if (preview > 0) {
                System.out.println("브라우저 확인 시간(초): " + preview);
                TimeUnit.SECONDS.sleep(preview);
            }
        } finally {
            try {
                tomcat.stop();
            } finally {
                tomcat.destroy();
            }
        }
    }
}
