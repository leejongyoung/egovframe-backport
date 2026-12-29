import java.io.File;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.InvalidPathException;
import java.nio.file.LinkOption;
import java.nio.file.Path;
import java.security.MessageDigest;
import java.util.Arrays;
import java.util.HexFormat;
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
    private static final Path MIXED = Path.of("한 글", "data file.csv");
    private static final String SHARE = "\\\\127.0.0.1\\egov-batch";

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

    private record Read(Path file, byte[] data) {
        static Read from(Path file) throws Exception {
            if (!Files.isRegularFile(file, LinkOption.NOFOLLOW_LINKS)) throw new AssertionError("일반 파일 필요");
            return new Read(file, Files.readAllBytes(file));
        }

        void requireAbsent() {
            if (!Files.notExists(file, LinkOption.NOFOLLOW_LINKS)) throw new AssertionError("이전 이름이 남음");
        }

        String relativeHex(Path root) {
            String relative = root.relativize(file).toString().replace(File.separatorChar, '/');
            return HexFormat.of().formatHex(relative.getBytes(StandardCharsets.UTF_8));
        }

        void report(Path root, String id, Read moved) throws Exception {
            requireAbsent();
            moved.requireAbsent();
            if (!Arrays.equals(data, moved.data)) throw new AssertionError(id);
            var hex = HexFormat.of();
            var sha = MessageDigest.getInstance("SHA-256");
            // 로컬 절대 경로는 남기지 않는다. UNC는 읽은 경로 자체에서 공유 루트를 구한다.
            String drive = file.getRoot().toString();
            String source = drive.startsWith("\\\\") ? drive : "local";
            System.out.println("READ " + id + " " + source + " " + relativeHex(root) + " " + hex.formatHex(data)
                    + " " + hex.formatHex(sha.digest(data)) + " " + moved.relativeHex(root)
                    + " " + hex.formatHex(sha.digest(moved.data)) + " removed");
        }
    }

    private static Read readLoopback(Path root, Path alias, Path target) throws Exception {
        // 기존 읽기 전용 공유만 사용한다. UNC로 writer.open()이나 변경 작업을 하지 않는다.
        String input = alias.resolve(root.relativize(target)).toString();
        configure(input);
        Path file = new FileSystemResource(input).getFile().toPath();
        if (!file.getRoot().toString().equals(SHARE + "\\") || !file.startsWith(alias)
                || !Files.isSameFile(alias, root) || !Files.isSameFile(file, target)) {
            throw new AssertionError("UNC 대상 불일치");
        }
        return Read.from(file);
    }

    private static void readback(Path root, String id, Path target, boolean loopback) throws Exception {
        Path alias = loopback ? Path.of(SHARE).resolve(root.getParent().getFileName()).resolve("files") : null;
        Read original = Read.from(target);
        Read shared = loopback ? readLoopback(root, alias, target) : null;
        Path renamed = Files.move(target, target.resolveSibling(target.getFileName() + ".renamed"));
        original.requireAbsent();
        if (loopback) shared.requireAbsent();
        Read moved = Read.from(renamed);
        Read sharedMoved = loopback ? readLoopback(root, alias, renamed) : null;
        Files.delete(renamed);
        original.report(root, id, moved);
        if (loopback) shared.report(alias, "unc-loopback", sharedMoved);
    }

    // 새 작업 폴더 안에서만 쓰고, 닫은 뒤 독립적으로 지정한 파일을 읽는다.
    private static void write(Path root, String id, String input, Path expected, boolean loopback) throws Exception {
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
        readback(root, id, target.toRealPath(), loopback);
    }

    private static void parse(String id, String input) throws Exception {
        try {
            configure(input);
            Path path = new FileSystemResource(input).getFile().toPath();
            String kind = path.isAbsolute() ? "absolute" : "relative";
            if (WINDOWS && path.getRoot() != null && path.getRoot().toString().equals(SHARE + "\\")) {
                kind = "unc";
            }
            System.out.println("PATH " + id + " " + kind);
        } catch (InvalidPathException error) {
            // Windows의 File이 구분자를 바꾼 뒤 Path로 변환할 수 있다.
            int index = error.getIndex();
            if (index < 0 || error.getInput().charAt(index) != ':') throw error;
            System.out.println("PATH " + id + " invalid-colon:" + index);
        }
    }

    private static void matrix(Path root, boolean loopback) throws Exception {
        String backslash = ".\\inputs\\other.csv";
        write(root, "backslash", backslash, WINDOWS ? Path.of("inputs", "other.csv") : Path.of(backslash), false);
        write(root, "korean", "./입력/자료.csv", Path.of("입력", "자료.csv"), false);
        write(root, "space", "./input files/data file.csv", Path.of("input files", "data file.csv"), false);
        write(root, "mixed", "./한 글/data file.csv", MIXED, loopback);
        Path decoded = Path.of("URI 경로", "a+b %20.csv");
        var uri = root.resolve(decoded).toUri();
        parse("absolute-uri", uri.toASCIIString());
        write(root, "decoded-uri", Path.of(uri).toString(), decoded, false);

        // 고정 경로는 설정·파싱만 한다. 상위 폴더나 다른 드라이브에서 읽거나 쓰지 않는다.
        parse("drive", "C:\\inputs\\x.csv");
        parse("drive-relative", "C:inputs\\x.csv");
        parse("unc", SHARE + "\\한 글\\data file.csv");
        parse("parent", "../x.csv");
        parse("drive-uri", "file:///C:/inputs/x.csv");
        parse("extra-colon", "C:\\inputs\\x:y.csv");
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
        if (URI.equals(args[1])) parse("guidance-uri", URI);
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
                write(root, "uri", URI, Path.of("file:.", "inputs", "csvData.csv"), false);
                if (Files.exists(root.resolve(TARGET))) throw new AssertionError("URI target");
            } else {
                write(root, "plain", args[1], TARGET, false);
                matrix(root, WINDOWS && args.length == 3 && args[2].equals("loopback"));
            }
        }
    }
}
