package org.egovframe.backport;

import java.time.LocalDate;
import java.util.Locale;

import org.apache.commons.logging.Log;
import org.junit.Test;
import org.springframework.aop.framework.ProxyFactory;
import org.springframework.beans.MutablePropertyValues;
import org.springframework.context.support.StaticApplicationContext;
import org.springframework.core.SpringVersion;
import org.springframework.expression.Expression;
import org.springframework.format.annotation.DateTimeFormat;
import org.springframework.format.support.DefaultFormattingConversionService;
import org.springframework.validation.BindingResult;
import org.springframework.validation.FieldError;
import org.springframework.web.bind.WebDataBinder;
import org.springframework.web.servlet.DispatcherServlet;

import static org.junit.Assert.assertArrayEquals;
import static org.junit.Assert.assertEquals;
import static org.junit.Assert.assertFalse;
import static org.junit.Assert.assertNotNull;
import static org.junit.Assert.assertNull;
import static org.junit.Assert.assertTrue;

/**
 * 두 실행환경에서 같은 방문 신청서를 입력하고 다시 표시할 때의 동작을 비교한다.
 * BOM 선언만으로는 전이 의존성 혼용을 알 수 없어 로드된 클래스의 JAR 버전도 확인한다.
 * 실제 서블릿 컨테이너의 요청 처리나 배포 앱의 구성, 보안 조치의 효과는 검증하지 않는다.
 */
public class FrameworkTest {
    @Test
    public void loadedFrameworkModulesMatchTheSelectedVersion() {
        String expected = System.getProperty("egov.framework");
        assertNotNull("egov.framework", expected);
        for (Class<?> type : new Class<?>[] {
                SpringVersion.class, Log.class, MutablePropertyValues.class, ProxyFactory.class,
                Expression.class, StaticApplicationContext.class, WebDataBinder.class, DispatcherServlet.class
        }) {
            assertEquals(type.getName(), expected, type.getPackage().getImplementationVersion());
        }
    }

    @Test
    public void mvcUsesOnlyTheServletNamespaceOfTheSelectedLine() throws ClassNotFoundException {
        String line = System.getProperty("egov.line");
        boolean line43 = "4.3.2".equals(line);
        assertTrue("egov.line=" + line, line43 || "5.1.0-Beta-2".equals(line));
        String api = line43 ? "javax.servlet.Servlet" : "jakarta.servlet.Servlet";
        String other = line43 ? "jakarta/servlet/Servlet.class" : "javax/servlet/Servlet.class";
        ClassLoader loader = DispatcherServlet.class.getClassLoader();
        assertTrue(api, Class.forName(api, false, loader).isAssignableFrom(DispatcherServlet.class));
        assertNull(other, loader.getResource(other));
    }

    @Test
    public void editableFieldsRoundTripWithoutChangingApplicationStatus() {
        ApplicationForm form = new ApplicationForm();
        BindingResult result = bind(form, new MutablePropertyValues()
                .add("visit.date", "2026/12/03")
                .add("visit.people", "3")
                .add("status", "submitted"));

        assertFalse(result.hasErrors());
        assertEquals(LocalDate.of(2026, 12, 3), form.getVisit().getDate());
        assertEquals("2026/12/03", result.getFieldValue("visit.date"));
        assertEquals(3, form.getVisit().getPeople());
        assertArrayEquals(new String[] {"status"}, result.getSuppressedFields());
        assertEquals("draft", form.getStatus());
    }

    @Test
    public void blankDateAndNonNumericCountResolveToDistinctKoreanMessages() {
        ApplicationForm form = new ApplicationForm();
        BindingResult result = bind(form, new MutablePropertyValues()
                .add("visit.date", "  ")
                .add("visit.people", "두 명"));

        assertEquals(2, result.getErrorCount());
        FieldError date = result.getFieldError("visit.date");
        FieldError people = result.getFieldError("visit.people");
        assertNotNull(date);
        assertNotNull(people);
        assertEquals("required", date.getCode());
        assertEquals("typeMismatch", people.getCode());
        assertEquals("두 명", people.getRejectedValue());
        assertEquals(1, form.getVisit().getPeople());

        try (StaticApplicationContext context = new StaticApplicationContext()) {
            context.addMessage("required", Locale.KOREAN, "필수 항목입니다.");
            context.addMessage("typeMismatch", Locale.KOREAN, "입력 형식을 확인하세요.");
            context.addMessage("typeMismatch.application.visit.people", Locale.KOREAN, "방문 인원은 숫자로 입력하세요.");
            context.refresh();
            assertEquals("필수 항목입니다.", context.getMessage(date, Locale.KOREAN));
            assertEquals("방문 인원은 숫자로 입력하세요.", context.getMessage(people, Locale.KOREAN));
        }
    }

    private static BindingResult bind(ApplicationForm form, MutablePropertyValues values) {
        WebDataBinder binder = new WebDataBinder(form, "application");
        binder.setConversionService(new DefaultFormattingConversionService());
        binder.setAllowedFields("visit.date", "visit.people");
        binder.setRequiredFields("visit.date", "visit.people");
        binder.bind(values);
        return binder.getBindingResult();
    }

    public static final class ApplicationForm {
        private final Visit visit = new Visit();
        private String status = "draft";

        public Visit getVisit() {
            return visit;
        }

        public String getStatus() {
            return status;
        }

        public void setStatus(String status) {
            this.status = status;
        }
    }

    public static final class Visit {
        @DateTimeFormat(pattern = "uuuu/MM/dd")
        private LocalDate date;
        private int people = 1;

        public LocalDate getDate() {
            return date;
        }

        public void setDate(LocalDate date) {
            this.date = date;
        }

        public int getPeople() {
            return people;
        }

        public void setPeople(int people) {
            this.people = people;
        }
    }
}
