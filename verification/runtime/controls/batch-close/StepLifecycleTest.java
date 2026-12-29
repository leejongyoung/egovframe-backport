package org.egovframe.rte.bat.core.item.file;

import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.List;

import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;
import org.springframework.batch.core.BatchStatus;
import org.springframework.batch.core.ExitStatus;
import org.springframework.batch.core.JobExecution;
import org.springframework.batch.core.JobParameters;
import org.springframework.batch.core.StepExecution;
import org.springframework.batch.core.repository.support.ResourcelessJobRepository;
import org.springframework.batch.core.step.builder.StepBuilder;
import org.springframework.batch.item.Chunk;
import org.springframework.batch.item.ExecutionContext;
import org.springframework.batch.item.ItemStreamException;
import org.springframework.batch.item.WriteFailedException;
import org.springframework.batch.item.file.transform.PassThroughLineAggregator;
import org.springframework.batch.support.transaction.ResourcelessTransactionManager;
import org.springframework.core.io.FileSystemResource;
import org.springframework.transaction.support.TransactionTemplate;

import static org.junit.jupiter.api.Assertions.*;

// 재시도 시험·패치와 독립적으로 직접 호출과 Spring Batch의 Step 실행을 구분한다.
class StepLifecycleTest {
    private static final String OLD = "OLD\n";
    private static final String LINE = "LINE-1\n";
    private final Chunk<String> chunk = new Chunk<>(List.of("LINE-1"));
    private final TransactionTemplate tx = new TransactionTemplate(new ResourcelessTransactionManager());
    private final EgovSafeFlatFileItemWriter<String> writer = new EgovSafeFlatFileItemWriter<>();
    @TempDir Path directory;
    private Path destination;
    private Path temporary;
    private Object key;

    private void configure(long limit) throws Exception {
        destination = Files.writeString(directory.resolve("out.dat"), OLD);
        temporary = directory.resolve("out.dat.egovtmp");
        writer.setResource(new FileSystemResource(destination));
        writer.setLineAggregator(new PassThroughLineAggregator<>());
        writer.setLineSeparator("\n");
        writer.setMaxFileSizeBytes(limit);
        writer.afterPropertiesSet();
    }

    private void open(long limit) throws Exception {
        configure(limit);
        writer.open(new ExecutionContext());
        key = Lifecycle.fileKey(temporary);
        checkOpen("");
    }

    @AfterEach
    void cleanup() {
        // 해제 단언은 이 정리보다 먼저 수행한다. 실패 시에도 writer 참조를 유지한다.
        if (key != null) writer.close();
    }

    private void checkOpen(String content) throws IOException {
        assertEquals(OLD, Files.readString(destination));
        assertEquals(content, Files.readString(temporary));
        assertEquals(key, Lifecycle.fileKey(temporary));
        assertTrue(Lifecycle.hasHandle(key));
    }

    private void write(Chunk<String> items) {
        try {
            writer.write(items);
        } catch (RuntimeException ex) {
            throw ex; // 크기 초과 예외를 트랜잭션 밖에서 확인한다.
        } catch (Exception ex) {
            throw new AssertionError(ex);
        }
    }

    private void rollback() throws IOException {
        tx.executeWithoutResult(status -> {
            write(chunk);
            status.setRollbackOnly();
        });
        checkOpen("");
    }

    private static StepExecution step(BatchStatus status) {
        var execution = new StepExecution("safeWriteStep", new JobExecution(1L));
        execution.setStatus(status);
        execution.setExitStatus(new ExitStatus(status.name()));
        return execution;
    }

    private void finish(String scenario, BatchStatus status, String content) throws IOException {
        checkOpen(content);
        long size = Files.size(temporary);
        var execution = step(status);
        assertEquals(execution.getExitStatus(), writer.afterStep(execution));
        assertFalse(Lifecycle.hasHandle(key));
        assertTrue(Files.notExists(temporary));
        String result = Files.readString(destination);
        assertEquals(status == BatchStatus.COMPLETED ? content : OLD, result);
        System.out.printf("step %s %s before=%dB handle=closed tmp=absent final=%s%n",
                scenario, status, size, result.strip());
    }

    @Test
    void commitReplacesPreviousFileOnlyOnCompletion() throws Exception {
        open(7);
        tx.executeWithoutResult(status -> write(chunk));
        finish("commit", BatchStatus.COMPLETED, LINE);
    }

    @Test
    void rollbackDoesNotCloseWriterOrReplacePreviousFile() throws Exception {
        open(7);
        rollback();
        finish("rollback", BatchStatus.FAILED, "");
    }

    @Test
    void retryCommitsRolledBackChunkExactlyOnce() throws Exception {
        open(7);
        rollback();
        tx.executeWithoutResult(status -> write(chunk));
        finish("rollback-retry", BatchStatus.COMPLETED, LINE);
    }

    @Test
    void exceptionRollsBackOnlyCurrentTransactionBeforeFailedStepCleanup() throws Exception {
        open(14);
        tx.executeWithoutResult(status -> write(chunk));
        checkOpen(LINE);
        assertThrowsExactly(WriteFailedException.class, () -> tx.executeWithoutResult(status -> {
            assertDoesNotThrow(() -> writer.write(new Chunk<>(List.of("LINE-2"))));
            write(new Chunk<>(List.of("LINE-23")));
        }));
        finish("WriteFailedException", BatchStatus.FAILED, LINE);
    }

    @Test
    void moveFailureClosesWriterButRetainsTemporaryFile() throws Exception {
        open(7);
        tx.executeWithoutResult(status -> write(chunk));
        checkOpen(LINE);
        Files.delete(destination);
        Path child = Files.writeString(Files.createDirectory(destination).resolve("keep"), OLD);
        var error = assertThrowsExactly(ItemStreamException.class, () -> writer.afterStep(step(BatchStatus.COMPLETED)));
        assertInstanceOf(IOException.class, error.getCause());
        assertFalse(Lifecycle.hasHandle(key));
        assertEquals(key, Lifecycle.fileKey(temporary));
        assertEquals(LINE, Files.readString(temporary));
        assertEquals(OLD, Files.readString(child));
        System.out.printf("step ItemStreamException handle=closed tmp=%dB final=directory%n", Files.size(temporary));
    }

    // writer만 등록한다. 직접 open·afterStep·close하지 않고 첫 두 청크의 읽기 시점에 관측한다.
    private StepExecution executeStep(String second) throws Exception {
        configure(14);
        var repository = new ResourcelessJobRepository();
        var input = List.of("LINE-1", second).iterator();
        var step = new StepBuilder("chunkStep", repository)
                .<String, String>chunk(1, new ResourcelessTransactionManager())
                .reader(() -> {
                    if (!input.hasNext()) return null;
                    if (key == null) {
                        key = Lifecycle.fileKey(temporary);
                        checkOpen("");
                    } else {
                        checkOpen(LINE);
                    }
                    return input.next();
                })
                .writer(writer)
                .build();
        var job = repository.createJobExecution("batchClose", new JobParameters());
        var execution = job.createStepExecution(step.getName());
        repository.add(execution);
        step.execute(execution);
        assertNotNull(key);
        assertFalse(Lifecycle.hasHandle(key));
        assertTrue(Files.notExists(temporary));
        System.out.printf("chunkStep %s written=%d rollback=%d handle=closed tmp=absent final=%dB%n",
                execution.getStatus(), execution.getWriteCount(), execution.getRollbackCount(), Files.size(destination));
        return execution;
    }

    @Test
    void managedStepPublishesBothChunksAtUtf8ByteLimit() throws Exception {
        var execution = executeStep("가나");
        assertEquals(BatchStatus.COMPLETED, execution.getStatus());
        assertTrue(execution.getFailureExceptions().isEmpty());
        assertEquals(2, execution.getWriteCount());
        assertEquals(0, execution.getRollbackCount());
        assertEquals(key, Lifecycle.fileKey(destination));
        assertEquals(LINE + "가나\n", Files.readString(destination));
        assertEquals(14, Files.size(destination));
    }

    @Test
    void managedStepRollsBackOversizedChunkAndDiscardsPriorCommit() throws Exception {
        var execution = executeStep("가나!");
        assertEquals(BatchStatus.FAILED, execution.getStatus());
        assertEquals(1, execution.getFailureExceptions().size());
        assertInstanceOf(WriteFailedException.class, execution.getFailureExceptions().get(0));
        assertEquals(1, execution.getWriteCount());
        assertEquals(1, execution.getRollbackCount());
        assertEquals(OLD, Files.readString(destination));
    }

    @Test
    void probeDetectsOpenHandleEvenAfterRenameAndUnlink() throws IOException {
        Path source = Files.createFile(directory.resolve("source"));
        Object id = Lifecycle.fileKey(source);
        try (var stream = Files.newOutputStream(source)) {
            Path renamed = Files.move(source, directory.resolve("renamed"));
            assertTrue(Lifecycle.hasHandle(id));
            Files.delete(renamed);
            assertTrue(Lifecycle.hasHandle(id));
        }
        assertFalse(Lifecycle.hasHandle(id));
    }
}
