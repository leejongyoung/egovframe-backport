package org.egovframe.rte.fdl.filehandling;

import java.io.File;
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.LinkOption;

import org.apache.commons.vfs2.FileName;
import org.apache.commons.vfs2.FileObject;
import org.apache.commons.vfs2.Selectors;
import org.apache.commons.vfs2.UserAuthenticator;
import org.apache.commons.vfs2.impl.DefaultFileSystemConfigBuilder;
import org.apache.commons.vfs2.provider.local.WindowsFileNameParser;
import org.junit.runner.JUnitCore;
import org.junit.runner.Request;
import org.junit.runner.Result;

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

    static String input(FileName name) throws IOException {
        assertEquals("1.8", System.getProperty("java.specification.version"));
        assertEquals("file", name.getScheme());
        assertTrue(Files.notExists(TARGET.toPath(), LinkOption.NOFOLLOW_LINKS));
        driveNames();
        if (File.separatorChar == '\\') {
            windowsInput(name);
        }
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
        assertTrue(fo.isFile());
        assertTrue(Files.isRegularFile(TARGET.toPath(), LinkOption.NOFOLLOW_LINKS));
        // LocalFileSystem은 사본 대신 실제로 연 로컬 파일을 돌려준다.
        File backing = fo.getFileSystem().replicateFile(fo, Selectors.SELECT_SELF);
        assertTrue(Files.isSameFile(TARGET.toPath(), backing.toPath()));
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
        Result result = new JUnitCore().run(Request.method(FilehandlingServiceTest.class, "testUserAuthentication"));
        if (result.getRunCount() != 1 || result.getIgnoreCount() != 0 || result.getAssumptionFailureCount() != 0
                || result.getFailureCount() > 1) {
            System.exit(2);
        }
        System.exit(result.wasSuccessful() ? 0 : 1);
    }
}
