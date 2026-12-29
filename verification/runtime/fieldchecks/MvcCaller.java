import org.egovframe.rte.ptl.mvc.validation.RteFieldChecks;

public final class MvcCaller {
    public static void main(String[] args) {
        new RteFieldChecks();
        if (!RteFieldChecks.validateEnglish("Backport", null, null, null)) {
            throw new AssertionError("validateEnglish");
        }
        System.out.println("validateEnglish=true");
    }
}
