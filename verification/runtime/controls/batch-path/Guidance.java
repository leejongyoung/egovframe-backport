import java.nio.file.Path;
import org.egovframe.rte.bat.item.DefaultItemGuidanceKeyTest;
import org.junit.platform.engine.discovery.DiscoverySelectors;
import org.junit.platform.engine.support.descriptor.MethodSource;
import org.junit.platform.launcher.core.LauncherDiscoveryRequestBuilder;
import org.junit.platform.launcher.core.LauncherFactory;
import org.junit.platform.launcher.listeners.SummaryGeneratingListener;
import org.junit.platform.launcher.TestExecutionListener;
import org.junit.platform.launcher.TestIdentifier;
import org.junit.platform.engine.TestExecutionResult;
import org.springframework.core.io.FileSystemResource;

public final class Guidance {
    public static void main(String[] args) {
        if (Runtime.version().feature() != 17) throw new IllegalStateException("JDK 17 필요");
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
        if (summary.getTotalFailureCount() != 0 || summary.getTestsFoundCount() != summary.getTestsSucceededCount()) {
            summary.printFailuresTo(new java.io.PrintWriter(System.err, true));
            System.exit(1);
        }
        // 설정 성공과 실제 파일 대상의 일치는 별개다. 파일을 열거나 쓰지 않는다.
        var file = new FileSystemResource(args[0]).getFile().toPath().normalize();
        System.out.println("TARGET " + file.equals(Path.of("inputs", "csvData.csv")));
    }
}
