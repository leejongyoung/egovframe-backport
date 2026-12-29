package org.egovframe.rte.bat.core.item.file;

import java.io.IOException;
import java.io.PrintWriter;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.List;

import org.junit.platform.engine.discovery.DiscoverySelectors;
import org.junit.platform.launcher.core.LauncherDiscoveryRequestBuilder;
import org.junit.platform.launcher.core.LauncherFactory;
import org.junit.platform.launcher.listeners.SummaryGeneratingListener;
import org.springframework.batch.item.Chunk;
import org.springframework.batch.item.WriteFailedException;

import static org.junit.jupiter.api.Assertions.*;

public final class Lifecycle {
    // 강한 참조를 유지해 GC에 의한 정리와 시험 자체의 정리를 구분한다.
    private static EgovSafeFlatFileItemWriter<String> opened;
    private static Path output;
    private static boolean overflow;

    private static boolean hasHandle() throws IOException {
        try (var entries = Files.newDirectoryStream(Path.of("/proc/self/fd"))) {
            for (var entry : entries) {
                if (Files.readSymbolicLink(entry).equals(output)) return true;
            }
        }
        return false;
    }

    // 별도 관측 사본에서만 롤백 직후 호출한다. 예외는 시험 바깥까지 전파돼야 한다.
    static void afterRollback(EgovSafeFlatFileItemWriter<String> writer) throws Exception {
        opened = writer;
        assertTrue(hasHandle(), "롤백 직후 핸들 미검출");
        assertEquals(0, Files.size(output));
        if (overflow) {
            writer.write(new Chunk<>(List.of("LINE-12")));
            fail("8바이트 청크가 7바이트 한도를 초과하지 않음");
        }
    }

    private static void observe(boolean patched, boolean exceptional) throws Exception {
        var test = new EgovSafeFlatFileItemWriterChunkRetryTest();
        test.tempDir = Files.createTempDirectory("retry-").toRealPath();
        output = test.tempDir.resolve("retry.dat.egovtmp");
        overflow = exceptional;
        opened = null;
        try {
            var retry = (org.junit.jupiter.api.function.Executable)
                    test::testRetriedChunkAfterRollbackIsNotRejectedWhenActualFileSizeIsWithinLimit;
            if (exceptional) assertThrowsExactly(WriteFailedException.class, retry);
            else assertDoesNotThrow(retry);
            assertNotNull(opened);
            assertEquals(exceptional ? "" : "LINE-1\n", Files.readString(output));
            assertFalse(Files.exists(test.tempDir.resolve("retry.dat")));
            boolean held = hasHandle();
            assertEquals(!patched, held, "메서드 종료 뒤 핸들 상태");
            System.out.printf("%s %s rollback=0B exit=%dB handle=%s%n",
                    patched ? "finally" : "original", exceptional ? "WriteFailedException" : "retry",
                    Files.size(output), held ? "open" : "closed");
        } finally {
            if (opened != null && !patched) opened.close();
        }
        assertFalse(hasHandle());
        Files.delete(output);
        Files.delete(test.tempDir);
    }

    public static void main(String[] args) throws Exception {
        if (Runtime.version().feature() != 17) throw new IllegalStateException("JDK 17 필요");
        if (args[0].equals("junit")) {
            var request = LauncherDiscoveryRequestBuilder.request().selectors(
                    DiscoverySelectors.selectClass(EgovSafeFlatFileItemWriterChunkRetryTest.class)).build();
            var listener = new SummaryGeneratingListener();
            LauncherFactory.create().execute(request, listener);
            var summary = listener.getSummary();
            summary.printFailuresTo(new PrintWriter(System.err, true));
            assertEquals(0, summary.getTotalFailureCount());
            assertEquals(1, summary.getTestsFoundCount());
            assertEquals(1, summary.getTestsSucceededCount());
            System.out.println(args[1] + " JUnit PASS");
        } else {
            boolean patched = args[1].equals("finally");
            observe(patched, false);
            observe(patched, true);
        }
    }
}
