package org.egovframe.rte.bat.core.item.file;

import java.io.IOException;
import java.io.PrintWriter;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.attribute.BasicFileAttributes;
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

    // 이름이 바뀌거나 삭제돼도 Linux의 같은 장치·inode를 가리키는 핸들을 추적한다.
    static Object fileKey(Path path) throws IOException {
        Object key = Files.readAttributes(path, BasicFileAttributes.class).fileKey();
        assertNotNull(key, "파일 식별자 없음");
        return key;
    }

    static boolean hasHandle(Object key) throws IOException {
        try (var entries = Files.newDirectoryStream(Path.of("/proc/self/fd"))) {
            for (var entry : entries) {
                if (key.equals(fileKey(entry))) return true;
            }
        }
        return false;
    }

    // 별도 관측 사본에서만 롤백 직후 호출한다. 예외는 시험 바깥까지 전파돼야 한다.
    static void afterRollback(EgovSafeFlatFileItemWriter<String> writer) throws Exception {
        opened = writer;
        assertTrue(hasHandle(fileKey(output)), "롤백 직후 핸들 미검출");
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
            boolean held = hasHandle(fileKey(output));
            assertEquals(!patched, held, "메서드 종료 뒤 핸들 상태");
            System.out.printf("%s %s rollback=0B exit=%dB handle=%s%n",
                    patched ? "finally" : "original", exceptional ? "WriteFailedException" : "retry",
                    Files.size(output), held ? "open" : "closed");
        } finally {
            if (opened != null && !patched) opened.close();
        }
        assertFalse(hasHandle(fileKey(output)));
        Files.delete(output);
        Files.delete(test.tempDir);
    }

    private static void junit(String arm, String name, int count) {
        var request = LauncherDiscoveryRequestBuilder.request().selectors(
                DiscoverySelectors.selectClass(Lifecycle.class.getPackageName() + "." + name)).build();
        var listener = new SummaryGeneratingListener();
        LauncherFactory.create().execute(request, listener);
        var summary = listener.getSummary();
        summary.printFailuresTo(new PrintWriter(System.err, true));
        assertEquals(0, summary.getTotalFailureCount());
        assertEquals(count, summary.getTestsFoundCount());
        assertEquals(count, summary.getTestsSucceededCount());
        System.out.printf("%s %s JUnit %d/%d PASS%n", arm, name, summary.getTestsSucceededCount(), count);
    }

    public static void main(String[] args) throws Exception {
        if (Runtime.version().feature() != 17) throw new IllegalStateException("JDK 17 필요");
        if (args[0].equals("junit")) {
            junit(args[1], "EgovSafeFlatFileItemWriterChunkRetryTest", 1);
            if (args[1].equals("original")) {
                junit("original", "EgovSafeFlatFileItemWriterTest", 5);
                junit("independent", "StepLifecycleTest", 10);
            }
        } else {
            boolean patched = args[1].equals("finally");
            observe(patched, false);
            observe(patched, true);
        }
    }
}
