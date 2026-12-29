package org.egovframe.backport;

import java.io.File;
import java.nio.file.Path;
import java.util.Arrays;
import java.util.List;
import java.util.Locale;
import java.util.stream.Stream;
import javax.tools.Diagnostic;
import javax.tools.DiagnosticCollector;
import javax.tools.JavaFileObject;
import javax.tools.ToolProvider;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;
import org.springframework.security.access.SecurityConfig;
import org.springframework.security.core.Authentication;
import org.springframework.security.web.FilterInvocation;

import static javax.tools.JavaFileObject.Kind.CLASS;
import static javax.tools.StandardLocation.CLASS_OUTPUT;
import static javax.tools.StandardLocation.CLASS_PATH;
import static org.junit.jupiter.api.Assertions.*;

class AccessTest {
    @Test
    void movedAndRetainedTypesComeFromTheManagedJars() throws Exception {
        String security = switch (System.getProperty("boot.version")) {
            case "4.1.3" -> "7.1.3";
            case "4.1.4" -> "7.1.4";
            default -> throw new AssertionError("Unexpected Boot version");
        };
        AccessConsumer.verifyOrigins(security, true);
    }

    @Test
    void interceptorKeepsTheConfiguredRoleMetadata() {
        AccessConsumer.verifyMetadata();
    }

    @Test
    void withoutAccessTheSameSourceCannotResolveLegacyTypes(@TempDir Path output) throws Exception {
        Path access = Path.of(SecurityConfig.class.getProtectionDomain().getCodeSource().getLocation().toURI());
        var jars = Arrays.stream(System.getProperty("surefire.test.class.path").split(File.pathSeparator))
                .filter(entry -> entry.endsWith(".jar")).map(Path::of).toList();
        assertTrue(jars.contains(access), access.toString());
        var compiler = ToolProvider.getSystemJavaCompiler();
        var diagnostics = new DiagnosticCollector<JavaFileObject>();
        try (var files = compiler.getStandardFileManager(diagnostics, Locale.ROOT, null)) {
            files.setLocationFromPaths(CLASS_OUTPUT, List.of(output));
            files.setLocationFromPaths(CLASS_PATH, jars.stream().filter(jar -> !jar.equals(access)).toList());
            assertNotNull(files.getJavaFileForInput(CLASS_PATH, Authentication.class.getName(), CLASS));
            assertNotNull(files.getJavaFileForInput(CLASS_PATH, FilterInvocation.class.getName(), CLASS));
            var moved = Stream.concat(Arrays.stream(AccessConsumer.FROM_CORE), Arrays.stream(AccessConsumer.FROM_WEB));
            for (Class<?> type : moved.toList()) {
                assertNull(files.getJavaFileForInput(CLASS_PATH, type.getName(), CLASS), type.getName());
            }
            var source = files.getJavaFileObjects("src/main/java/org/egovframe/backport/AccessConsumer.java");
            var options = List.of("-proc:none", "--release", "17");
            assertFalse(compiler.getTask(null, files, diagnostics, options, null, source).call());
            var errors = diagnostics.getDiagnostics().stream().filter(d -> d.getKind() == Diagnostic.Kind.ERROR).toList();
            System.out.println("javac without " + access.getFileName() + ": " + errors);
            for (var error : errors) {
                assertTrue(error.getCode().startsWith("compiler.err.cant.resolve")
                        || error.getCode().equals("compiler.err.doesnt.exist"), error::toString);
            }
            for (String name : List.of("SecurityConfig", "FilterSecurityInterceptor")) {
                assertTrue(errors.stream().anyMatch(d -> d.getMessage(Locale.ROOT).contains(name)), name);
            }
        }
    }
}
