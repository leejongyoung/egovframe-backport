import java.net.InetAddress;
import java.net.URL;
import java.net.URLClassLoader;
import java.nio.file.Files;
import java.nio.file.Path;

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

/** 한 JVM은 한 WAR만 배포한다. 부모 프로세스가 표준 입력을 닫으면 종료한다. */
public final class WarServer {
    private static URL source(Class<?> type) {
        return type.getProtectionDomain().getCodeSource().getLocation();
    }

    private static URLClassLoader containerParent() {
        // 컨테이너의 클래스 객체는 공유하되 기동 도구와 그 디렉터리는 WAR에 노출하지 않는다.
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

    private static boolean paused(Context app) throws Exception {
        var loader = app.getLoader().getClassLoader();
        var web = loader.loadClass("org.springframework.web.context.WebApplicationContext");
        var root = web.cast(app.getServletContext().getAttribute(web.getName() + ".ROOT"));
        var getBean = web.getMethod("getBean", Class.class);
        var window = loader.loadClass("org.egovframe.backport.portal.WriteWindow");
        boolean paused = (boolean) window.getMethod("paused").invoke(getBean.invoke(root, window));
        var database = getBean.invoke(root, javax.sql.DataSource.class);
        var driver = loader.loadClass("org.springframework.jdbc.datasource.DriverManagerDataSource");
        if (!Boolean.toString(paused).equals(System.getenv("PORTAL_PAUSED"))
                || !(paused ? "portal_reader" : "portal").equals(driver.getMethod("getUsername").invoke(database))
                || !System.getenv("PORTAL_JDBCURL").equals(driver.getMethod("getUrl").invoke(database))) {
            throw new IllegalStateException("포털 쓰기 중지 상태 또는 시험 DB 연결 설정 불일치");
        }
        return paused;
    }

    private static String verify(Context app) throws Exception {
        if (app.getState() != LifecycleState.STARTED) {
            throw new IllegalStateException("WAR 배포 실패: " + app.getState());
        }
        var servlet = app.getServletContext();
        var dispatcher = servlet.getServletRegistration("dispatcherServlet");
        if (dispatcher == null || !dispatcher.getMappings().contains("/")) {
            throw new IllegalStateException("포털 DispatcherServlet 미등록");
        }
        var loader = app.getLoader().getClassLoader();
        var portal = loader.loadClass("org.egovframe.backport.portal.PortalApplication");
        var spring = loader.loadClass("org.springframework.boot.SpringApplication");
        if (loader.loadClass(Servlet.class.getName()) != Servlet.class || loader.getResource("WarServer.class") != null
                || portal.getClassLoader() != loader || spring.getClassLoader() != loader) {
            throw new IllegalStateException("WAR와 컨테이너의 클래스 경로 분리 실패");
        }
        String boot = spring.getPackage().getImplementationVersion();
        String tomcat = switch (boot) {
            case "3.5.16" -> "10.1.55";
            case "4.1.4" -> "11.0.30";
            default -> throw new IllegalStateException("지원하지 않는 Boot: " + boot);
        };
        Path core = Path.of(source(Tomcat.class).toURI());
        if (!Files.isRegularFile(core) || !core.getFileName().toString().equals("tomcat-embed-core-" + tomcat + ".jar")
                || !source(Tomcat.class).equals(source(Servlet.class))
                || !("Apache Tomcat/" + tomcat).equals(servlet.getServerInfo()) || servlet.getMajorVersion() != 6
                || servlet.getMinorVersion() != (boot.equals("3.5.16") ? 0 : 1)) {
            throw new IllegalStateException("Boot " + boot + "와 외부 컨테이너 불일치: " + servlet.getServerInfo());
        }
        Path web = Path.of(servlet.getRealPath("/WEB-INF/"));
        if (!Files.isSameFile(Path.of(source(portal).toURI()), web.resolve("classes"))
                || !Files.isSameFile(Path.of(source(spring).toURI()), web.resolve("lib/spring-boot-" + boot + ".jar"))) {
            throw new IllegalStateException("포털 또는 Boot가 배포한 WAR 외부에서 로드됐습니다.");
        }
        return "PORTAL_RUNTIME=jdk:" + Runtime.version().feature() + " boot:" + boot
                + " tomcat:" + tomcat + " source:external paused:" + paused(app);
    }

    public static void main(String[] args) throws Exception {
        if (args.length != 3 || !Path.of(args[0]).isAbsolute() || !Files.isRegularFile(Path.of(args[0]))
                || !args[0].endsWith(".war") || System.getenv("PORTAL_JDBCURL") == null) {
            throw new IllegalArgumentException("WAR 절대 경로, 새 서버 디렉터리, 시험 DB 환경이 필요합니다.");
        }
        if (Runtime.version().feature() != Integer.parseInt(args[2])
                || !Files.isSameFile(Path.of(System.getProperty("java.home")), Path.of(System.getenv("JAVA_HOME")))) {
            throw new IllegalStateException("요청한 JDK와 실제 외부 JVM 불일치");
        }
        Path war = Path.of(args[0]).toRealPath();
        Path base = Files.createDirectory(Path.of(args[1])).toRealPath();
        try (var parent = containerParent()) {
            var server = new Tomcat();
            server.setBaseDir(base.toString());
            server.setAddDefaultWebXmlToWebapp(false);
            var host = (StandardHost) server.getHost();
            host.setAppBase(Files.createDirectory(base.resolve("webapps")).toString());
            host.setParentClassLoader(parent);
            host.setUnpackWARs(true);
            host.setAutoDeploy(false);
            var protocol = new Http11NioProtocol();
            protocol.setAddress(InetAddress.getByName("127.0.0.1"));
            var connector = new Connector(protocol);
            connector.setPort(0);
            server.setConnector(connector);
            var app = server.addWebapp("", war.toString());
            ((StandardJarScanner) app.getJarScanner()).setScanClassPath(false);
            try {
                server.start();
                String runtime = verify(app);
                ((StandardManager) app.getManager()).setPathname(null);
                if (connector.getState() != LifecycleState.STARTED || connector.getLocalPort() <= 0) {
                    throw new IllegalStateException("HTTP 포트 열기 실패");
                }
                System.out.println(runtime);
                System.out.println("PORTAL_READY=" + connector.getLocalPort());
                System.out.flush();
                while (System.in.read() != -1) {
                    // 종료 신호는 입력값이 아니라 파이프의 EOF다.
                }
            } finally {
                try {
                    server.stop();
                } finally {
                    server.destroy();
                }
            }
        }
    }
}
