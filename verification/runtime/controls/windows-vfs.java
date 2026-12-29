package org.egovframe.rte.fdl.filehandling;

import java.io.DataInputStream;
import java.io.File;
import java.io.IOException;
import java.io.OutputStream;
import java.net.URI;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.LinkOption;
import java.nio.file.Path;
import java.nio.file.Paths;
import java.nio.file.StandardOpenOption;
import java.util.Base64;

import org.apache.commons.vfs2.FileName;
import org.apache.commons.vfs2.FileObject;
import org.apache.commons.vfs2.FileSystemManager;
import org.apache.commons.vfs2.Selectors;
import org.apache.commons.vfs2.UserAuthenticator;
import org.apache.commons.vfs2.VFS;
import org.apache.commons.vfs2.impl.DefaultFileSystemConfigBuilder;
import org.apache.commons.vfs2.provider.UriParser;
import org.apache.commons.vfs2.provider.local.WindowsFileNameParser;
import org.junit.runner.Description;
import org.junit.runner.JUnitCore;
import org.junit.runner.Request;
import org.junit.runner.Result;
import org.junit.runner.notification.RunListener;

import static org.junit.Assert.*;

class VfsControl {
    private static final String ARM = System.getProperty("vfs.arm");
    private static final File TARGET = new File("testfolder/file1.txt").getAbsoluteFile();

    private static void mark(String stage) {
        System.err.println("EGOV_VFS " + ARM + " " + stage);
    }

    // 이름만 해석한다. Linux 파일 시스템에 Windows 경로를 열지 않는다.
    private static void driveNames() throws IOException {
        WindowsFileNameParser parser = new WindowsFileNameParser();
        String tail = "/work%20dir/testfolder/file1.txt";
        FileName c = parser.parseUri(null, null, "file:///C:" + tail);
        FileName d = parser.parseUri(null, null, "file:///D:" + tail);
        assertEquals(c.getPath(), d.getPath());
        assertFalse(parser.isAbsoluteName(d.getPath()));
        assertNotEquals(c.getRootURI(), d.getRootURI());
        assertNotEquals(c.getURI(), d.getURI());
        for (FileName name : new FileName[] { c, d }) {
            String absolute = (name == c ? "C:" : "D:") + "\\work dir\\testfolder\\file1.txt";
            assertTrue(parser.isAbsoluteName(absolute));
            for (String input : new String[] { absolute, name.getURI() }) {
                FileName restored = parser.parseUri(null, name, input);
                assertEquals(name.getRootURI(), restored.getRootURI());
                assertEquals(name.getPath(), restored.getPath());
                assertEquals(name.getURI(), restored.getURI());
            }
        }
    }

    // 위의 고정 예시와 별개로 이번 시험의 실제 드라이브·공백 경로를 확인한다.
    private static void windowsInput(FileName name) throws IOException {
        String path = TARGET.getAbsolutePath();
        WindowsFileNameParser parser = new WindowsFileNameParser();
        assertTrue(path.matches("[A-Za-z]:\\\\.*"));
        assertTrue(path.contains("\\work dir\\"));
        assertTrue(parser.isAbsoluteName(path));
        assertFalse(parser.isAbsoluteName(name.getPath()));
        assertTrue(name.getURI().startsWith("file:"));
        for (String input : new String[] { path, name.getURI() }) {
            FileName restored = parser.parseUri(null, name, input);
            assertEquals(name.getRootURI(), restored.getRootURI());
            assertEquals(name.getPath(), restored.getPath());
            assertEquals(name.getURI(), restored.getURI());
        }
        mark("windows");
    }

    private static void sameFile(Path target, FileObject file) throws IOException {
        assertTrue(file.isFile());
        assertTrue(Files.isRegularFile(target, LinkOption.NOFOLLOW_LINKS));
        // LocalFileSystem은 사본 대신 실제로 연 로컬 파일을 돌려준다.
        Path backing = file.getFileSystem().replicateFile(file, Selectors.SELECT_SELF).toPath();
        assertTrue(Files.isSameFile(target, backing));
        assertEquals(target.toRealPath(), backing.toRealPath());
    }

    private static void record(Path target, byte[] data) {
        // Windows의 기본 출력 문자셋과 관계없이 이번 파일의 경로와 짧은 시험 바이트만 남긴다.
        mark("file=" + target.toFile().toURI().toASCIIString() + "," + Base64.getEncoder().encodeToString(data));
    }

    // 한 파일을 네 표기로 차례로 열어 앞 표기의 쓰기 결과부터 확인한다.
    private static void roundTrip() throws IOException {
        mark("seed");
        File relative = new File("roundtrip/한글 자료/원본 #50%.txt");
        Path target = relative.toPath().toAbsolutePath();
        Files.createDirectories(target.getParent());
        String text = "한글 원본\n";
        Files.write(target, text.getBytes(StandardCharsets.UTF_8), StandardOpenOption.CREATE_NEW);
        URI escaped = target.toFile().toURI();
        assertTrue(Files.isSameFile(target, Paths.get(URI.create(escaped.toASCIIString()))));
        FileSystemManager manager = VFS.getManager();
        String vfsUri = null;
        byte[] observed = null;
        for (String form : new String[] { "native-file", "absolute-name", "vfs-uri", "escaped-uri" }) {
            mark(form);
            FileObject resolved;
            switch (form) {
                case "native-file": resolved = manager.toFileObject(relative); break;
                case "absolute-name": resolved = manager.resolveFile(UriParser.encode(target.toString())); break;
                case "vfs-uri": resolved = manager.resolveFile(vfsUri); break;
                case "escaped-uri": resolved = manager.resolveFile(escaped.toString()); break;
                default: throw new IllegalArgumentException();
            }
            try (FileObject file = resolved) {
                sameFile(target, file);
                if (vfsUri == null) {
                    vfsUri = file.getName().getURI();
                }
                assertEquals(vfsUri, file.getName().getURI());
                byte[] expected = text.getBytes(StandardCharsets.UTF_8);
                try (DataInputStream in = new DataInputStream(file.getContent().getInputStream())) {
                    byte[] read = new byte[expected.length];
                    in.readFully(read);
                    assertEquals(-1, in.read());
                    assertArrayEquals(expected, read);
                }
                String suffix = form + "\n";
                try (OutputStream out = file.getContent().getOutputStream(true)) {
                    out.write(suffix.getBytes(StandardCharsets.UTF_8));
                }
                text += suffix;
                observed = Files.readAllBytes(target);
                assertArrayEquals(text.getBytes(StandardCharsets.UTF_8), observed);
            }
        }
        record(target, observed);
    }

    static String input(FileName name) throws IOException {
        assertEquals("1.8", System.getProperty("java.specification.version"));
        assertEquals("file", name.getScheme());
        assertTrue(Files.notExists(TARGET.toPath(), LinkOption.NOFOLLOW_LINKS));
        driveNames();
        if (File.separatorChar == '\\') {
            windowsInput(name);
        }
        roundTrip();
        String input;
        switch (ARM) {
            case "path": input = name.getPath(); break;
            case "absolute": input = TARGET.getAbsolutePath(); break;
            case "uri": input = name.getURI(); break;
            default: throw new IllegalArgumentException();
        }
        mark("resolve");
        return input;
    }

    static void beforeCreate(FileObject file, FileObject fo) throws IOException {
        mark("name");
        assertEquals(file.getName().getRootURI(), fo.getName().getRootURI());
        assertEquals(file.getName().getURI(), fo.getName().getURI());
        assertFalse(fo.exists());
        mark("create");
    }

    static void afterCreate(FileObject fo, UserAuthenticator auth) throws IOException {
        mark("identity");
        sameFile(TARGET.toPath(), fo);
        assertEquals(0L, Files.size(TARGET.toPath()));
        record(TARGET.toPath(), Files.readAllBytes(TARGET.toPath()));
        mark("authenticator");
        assertNotNull(auth);
        UserAuthenticator resolved = DefaultFileSystemConfigBuilder.getInstance()
                .getUserAuthenticator(fo.getFileSystem().getFileSystemOptions());
        if (resolved != auth) {
            mark(resolved == null ? "missing" : "different");
            fail("authenticator not retained");
        }
        mark("passed");
    }

    public static void main(String[] args) throws Exception {
        JUnitCore junit = new JUnitCore();
        junit.addListener(new RunListener() {
            @Override
            public void testStarted(Description description) {
                mark("case=" + description.getClassName() + "#" + description.getMethodName());
            }
        });
        Result result = junit.run(Request.method(FilehandlingServiceTest.class, "testUserAuthentication"));
        if (result.getRunCount() != 1 || result.getIgnoreCount() != 0 || result.getAssumptionFailureCount() != 0
                || result.getFailureCount() > 1) {
            System.exit(2);
        }
        System.exit(result.wasSuccessful() ? 0 : 1);
    }
}
