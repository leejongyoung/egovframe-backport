import java.io.File;
import java.nio.file.Files;
import java.nio.file.InvalidPathException;
import java.nio.file.Path;
import java.util.Arrays;
import org.egovframe.rte.bat.item.DefaultItemGuidanceKeyTest;
import org.egovframe.rte.bat.item.DefaultItemWriter;
import org.junit.platform.engine.discovery.DiscoverySelectors;
import org.junit.platform.engine.support.descriptor.MethodSource;
import org.junit.platform.launcher.core.LauncherDiscoveryRequestBuilder;
import org.junit.platform.launcher.core.LauncherFactory;
import org.junit.platform.launcher.listeners.SummaryGeneratingListener;
import org.junit.platform.launcher.TestExecutionListener;
import org.junit.platform.launcher.TestIdentifier;
import org.junit.platform.engine.TestExecutionResult;
import org.opentest4j.AssertionFailedError;
import org.springframework.batch.core.JobExecution;
import org.springframework.batch.core.JobParametersBuilder;
import org.springframework.batch.item.Chunk;
import org.springframework.batch.item.ExecutionContext;
import org.springframework.core.io.FileSystemResource;

public final class Guidance {
    private static final boolean WINDOWS = File.separatorChar == '\\';
    private static final String URI = "file:./inputs/csvData.csv";
    private static final Path TARGET = Path.of("inputs", "csvData.csv");

    public static final class Row {
        public String getName() { return "sample"; }
        public int getAge() { return 17; }
    }

    private static DefaultItemWriter<Row> configure(String input) throws Exception {
        var parameters = new JobParametersBuilder()
                .addString("step1.writer.resource.type", "delimitedFile")
                .addString("step1.writer.resource.name", input)
                .addString("step1.writer.delimiter", ",")
                .addString("step1.writer.field.names", "name,age").toJobParameters();
        var writer = new DefaultItemWriter<Row>();
        writer.beforeStep(new JobExecution(1L, parameters).createStepExecution("step1"));
        return writer;
    }

    // 고정한 상대 경로만 새 작업 폴더에서 열고, 닫은 뒤 독립적으로 지정한 파일을 읽는다.
    private static void write(Path root, String id, String input, Path expected) throws Exception {
        Path actual = root.resolve(new FileSystemResource(input).getFile().toPath()).normalize();
        Path target = root.resolve(expected);
        if (!actual.equals(target) || !actual.startsWith(root)) throw new AssertionError(id);
        Files.createDirectories(actual.getParent());
        if (!actual.getParent().toRealPath().startsWith(root) || Files.exists(actual)) throw new AssertionError(id);
        var writer = configure(input);
        try {
            writer.open(new ExecutionContext());
            writer.write(Chunk.of(new Row()));
        } finally {
            writer.close();
        }
        if (!Files.readString(target).equals("sample,17" + System.lineSeparator())) throw new AssertionError(id);
        System.out.println("WRITE " + id);
    }

    private static void matrix(Path root) throws Exception {
        String backslash = ".\\inputs\\other.csv";
        write(root, "backslash", backslash, WINDOWS ? Path.of("inputs", "other.csv") : Path.of(backslash));
        write(root, "space", "./한 글/data file.csv", Path.of("한 글", "data file.csv"));
        // 드라이브·UNC·상위 폴더는 경로 파싱만 한다. 파일 시스템 조회나 쓰기는 하지 않는다.
        for (String input : new String[]{"C:\\inputs\\x.csv", "C:inputs\\x.csv", "\\\\host\\share\\x.csv", "../x.csv"}) {
            Path path = new FileSystemResource(input).getFile().toPath();
            if (path.isAbsolute() != (WINDOWS && (input.startsWith("C:\\") || input.startsWith("\\\\")))
                    || path.normalize().equals(TARGET)) throw new AssertionError(input);
        }
        for (String input : new String[]{URI, "file:///C:/inputs/x.csv", "C:\\inputs\\x:y.csv"}) {
            try {
                configure(input);
                if (WINDOWS) throw new AssertionError(input);
            } catch (InvalidPathException error) {
                if (!WINDOWS || error.getIndex() != input.indexOf(':', input.startsWith("C:") ? 2 : 0)) throw error;
            }
        }
        System.out.println("MATRIX OK");
    }

    public static void main(String[] args) throws Exception {
        if (Runtime.version().feature() != 17 || WINDOWS != args[0].equals("windows")
                || (WINDOWS && !System.getProperty("os.arch").equals("amd64"))) {
            System.err.println("JDK 17 또는 실행 플랫폼 불일치");
            System.exit(2);
        }
        var request = LauncherDiscoveryRequestBuilder.request()
                .selectors(DiscoverySelectors.selectClass(DefaultItemGuidanceKeyTest.class)).build();
        var listener = new SummaryGeneratingListener();
        LauncherFactory.create().execute(request, listener, new TestExecutionListener() {
            @Override
            public void executionFinished(TestIdentifier test, TestExecutionResult result) {
                if (test.isTest() && result.getStatus() == TestExecutionResult.Status.SUCCESSFUL) {
                    var method = (MethodSource) test.getSource().orElseThrow();
                    System.out.println("PASS " + method.getMethodName());
                }
            }
        });
        var summary = listener.getSummary();
        boolean negative = WINDOWS && URI.equals(args[1]);
        if (summary.getTestsFoundCount() != 6 || summary.getTestsSucceededCount() != (negative ? 5 : 6)
                || summary.getTotalFailureCount() != (negative ? 1 : 0)) {
            summary.printFailuresTo(new java.io.PrintWriter(System.err, true));
            System.exit(1);
        }
        if (negative) {
            Throwable failure = summary.getFailures().get(0).getException();
            if (!(failure instanceof AssertionFailedError) || Arrays.stream(failure.getStackTrace()).noneMatch(frame ->
                    frame.getClassName().equals(DefaultItemGuidanceKeyTest.class.getName())
                    && frame.getMethodName().equals("writerDelimitedFileGuidance") && frame.getLineNumber() == 105))
                throw new AssertionError(failure);
            System.out.println("FAIL writerDelimitedFileGuidance:105");
        } else {
            Path root = Path.of("").toRealPath();
            if (!root.equals(Path.of(System.getProperty("java.io.tmpdir")).toRealPath().resolve("files")))
                throw new AssertionError("격리 폴더 불일치");
            if (URI.equals(args[1])) {
                write(root, "uri", URI, Path.of("file:.", "inputs", "csvData.csv"));
                if (Files.exists(root.resolve(TARGET))) throw new AssertionError("URI target");
            } else {
                write(root, "plain", args[1], TARGET);
                matrix(root);
            }
        }
    }
}
