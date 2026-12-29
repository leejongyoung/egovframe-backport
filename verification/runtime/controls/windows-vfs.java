import java.io.File;

import org.apache.commons.vfs2.FileName;
import org.apache.commons.vfs2.provider.local.WindowsFileNameParser;
import org.egovframe.rte.fdl.filehandling.FilehandlingServiceTest;
import org.junit.runner.JUnitCore;
import org.junit.runner.Request;
import org.junit.runner.Result;

import static org.junit.Assert.*;

class VfsControl {
    // 이름만 해석한다. Linux 파일 시스템에 Windows 경로를 열지 않는다.
    private static void driveNames() throws Exception {
        WindowsFileNameParser parser = new WindowsFileNameParser();
        String tail = "/work%20dir/testfolder/file1.txt";
        FileName c = parser.parseUri(null, null, "file:///C:" + tail);
        FileName d = parser.parseUri(null, null, "file:///D:" + tail);
        assertEquals(c.getPath(), d.getPath());
        assertFalse(parser.isAbsoluteName(d.getPath()));
        assertNotEquals(c.getRootURI(), d.getRootURI());
        assertNotEquals(c.getURI(), d.getURI());
        for (FileName name : new FileName[] { c, d }) {
            FileName restored = parser.parseUri(null, null, name.getURI());
            assertEquals(name.getRootURI(), restored.getRootURI());
            assertEquals(name.getPath(), restored.getPath());
            assertEquals(name.getURI(), restored.getURI());
        }
    }

    public static void main(String[] args) throws Exception {
        driveNames();
        File target = new File("testfolder/file1.txt");
        assertFalse(target.exists());
        Result result = new JUnitCore().run(Request.method(FilehandlingServiceTest.class, "testUserAuthentication"));
        assertEquals(1, result.getRunCount());
        assertEquals(0, result.getIgnoreCount());
        assertEquals(0, result.getAssumptionFailureCount());
        if (!result.wasSuccessful()) {
            Throwable failure = result.getFailures().get(0).getException();
            if (result.getFailureCount() == 1 && failure instanceof AssertionError
                    && "missing authenticator".equals(failure.getMessage()) && target.isFile()) {
                System.exit(3);
            }
            System.err.println(failure.getClass().getName());
            System.exit(1);
        }
        assertTrue(target.isFile());
    }
}
