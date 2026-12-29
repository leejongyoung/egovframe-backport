package org.egovframe.backport;

import java.io.File;
import java.io.IOException;
import java.io.InputStream;
import java.net.HttpURLConnection;
import java.net.InetAddress;
import java.net.Proxy;
import java.net.URI;
import java.net.URL;
import java.util.Collections;

import org.apache.catalina.Context;
import org.apache.catalina.connector.Connector;
import org.apache.catalina.startup.Tomcat;
import org.apache.coyote.http11.Http11NioProtocol;
import org.junit.AfterClass;
import org.junit.BeforeClass;
import org.junit.ClassRule;
import org.junit.Test;
import org.junit.rules.TemporaryFolder;
import org.springframework.http.MediaType;
import org.springframework.util.StreamUtils;
import org.springframework.web.HttpRequestHandler;
import org.springframework.web.context.ContextLoaderListener;
import org.springframework.web.context.support.GenericWebApplicationContext;
import org.springframework.web.context.support.HttpRequestHandlerServlet;

import static java.nio.charset.StandardCharsets.UTF_8;
import static org.junit.Assert.assertArrayEquals;
import static org.junit.Assert.assertEquals;
import static org.junit.Assert.assertFalse;
import static org.junit.Assert.assertNull;
import static org.junit.Assert.assertTrue;

public class TomcatTest {
    @ClassRule
    public static final TemporaryFolder WORK = TemporaryFolder.builder()
            .parentFolder(new File(System.getProperty("test.directory"))).assureDeletion().build();

    private static final String HOST = "127.0.0.1";
    private static final Tomcat TOMCAT = new Tomcat();
    private static final GenericWebApplicationContext APPLICATION = new GenericWebApplicationContext();
    private static final HttpRequestHandlerServlet SERVLET = new HttpRequestHandlerServlet();

    @BeforeClass
    public static void start() throws Exception {
        TOMCAT.setBaseDir(WORK.newFolder("tomcat").getAbsolutePath());
        Http11NioProtocol http = new Http11NioProtocol();
        http.setAddress(InetAddress.getByName(HOST));
        Connector connector = new Connector(http);
        connector.setPort(0);
        connector.setURIEncoding(UTF_8.name());
        TOMCAT.setConnector(connector);

        // HttpRequestHandler의 두 인자는 선택한 Spring Web의 javax 또는 jakarta 타입으로 컴파일된다.
        HttpRequestHandler handler = (request, response) -> {
            response.setContentType("text/plain");
            response.setCharacterEncoding(UTF_8.name());
            response.getWriter().write(request.getServletPath() + ": " + request.getParameter("area"));
        };
        APPLICATION.getBeanFactory().registerSingleton("visit", handler);
        Context context = TOMCAT.addContext("", WORK.newFolder("site").getAbsolutePath());
        context.addServletContainerInitializer((classes, root) ->
                root.addListener(new ContextLoaderListener(APPLICATION)), Collections.emptySet());
        Tomcat.addServlet(context, "visit", SERVLET).setLoadOnStartup(1);
        context.addServletMapping("/방문", "visit");

        TOMCAT.start();
        assertTrue(context.getState().isAvailable());
        assertTrue(connector.getLocalPort() > 0);
    }

    @AfterClass
    public static void stop() throws Exception {
        try {
            TOMCAT.stop();
        } finally {
            TOMCAT.destroy();
        }
        assertFalse(APPLICATION.isActive());
    }

    @Test
    public void containerAndSpringUseTheSelectedServletApi() throws ClassNotFoundException {
        String line = System.getProperty("egov.line");
        boolean line43 = "4.3.2".equals(line);
        assertTrue("egov.line=" + line, line43 || "5.1.0-Beta-2".equals(line));
        assertEquals(line43 ? "1.8" : "17", System.getProperty("java.specification.version"));
        String spring = SERVLET.getClass().getPackage().getImplementationVersion();
        String server = SERVLET.getServletContext().getServerInfo();
        assertEquals(System.getProperty("egov.framework"), spring);
        assertEquals("Apache Tomcat/" + System.getProperty("tomcat.version"), server);
        assertEquals(line43 ? 4 : 6, SERVLET.getServletContext().getMajorVersion());
        assertEquals(0, SERVLET.getServletContext().getMinorVersion());
        String api = line43 ? "javax.servlet.Servlet" : "jakarta.servlet.Servlet";
        String other = line43 ? "jakarta/servlet/Servlet.class" : "javax/servlet/Servlet.class";
        ClassLoader loader = SERVLET.getClass().getClassLoader();
        assertTrue(api, Class.forName(api, false, loader).isInstance(SERVLET));
        assertNull(other, loader.getResource(other));
        System.out.println("EGOV_TOMCAT_RUNTIME " + server + " " + spring);
    }

    @Test
    public void koreanPathAndQueryReachSpringAndReturnUtf8Text() throws IOException {
        HttpURLConnection connection = get("/방문?area=서울");
        try {
            assertEquals(200, connection.getResponseCode());
            assertEquals(new MediaType("text", "plain", UTF_8), MediaType.parseMediaType(connection.getContentType()));
            try (InputStream body = connection.getInputStream()) {
                assertArrayEquals("/방문: 서울".getBytes(UTF_8), StreamUtils.copyToByteArray(body));
            }
        } finally {
            connection.disconnect();
        }
    }

    @Test
    public void unmappedPathReturnsNotFound() throws IOException {
        HttpURLConnection connection = get("/missing");
        try {
            assertEquals(404, connection.getResponseCode());
        } finally {
            connection.disconnect();
        }
    }

    private static HttpURLConnection get(String path) throws IOException {
        URI uri = URI.create("http://" + HOST + ":" + TOMCAT.getConnector().getLocalPort() + path);
        URL url = new URL(uri.toASCIIString());
        HttpURLConnection connection = (HttpURLConnection) url.openConnection(Proxy.NO_PROXY);
        connection.setInstanceFollowRedirects(false);
        connection.setConnectTimeout(5000);
        connection.setReadTimeout(5000);
        return connection;
    }
}
