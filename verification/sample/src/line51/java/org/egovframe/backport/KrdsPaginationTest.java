package org.egovframe.backport;

import egovframework.example.cmmn.web.EgovKrdsPaginationRenderer;
import java.util.Locale;
import org.egovframe.rte.ptl.mvc.tags.ui.pagination.PaginationInfo;
import org.junit.After;
import org.junit.Before;
import org.junit.Test;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.context.i18n.LocaleContext;
import org.springframework.context.i18n.LocaleContextHolder;
import org.springframework.context.support.StaticMessageSource;
import org.springframework.mock.web.MockServletContext;
import org.springframework.util.StringUtils;
import org.springframework.web.context.support.AnnotationConfigWebApplicationContext;

import static org.junit.Assert.assertEquals;
import static org.junit.Assert.assertFalse;
import static org.junit.Assert.assertTrue;

public class KrdsPaginationTest {
    @Configuration(proxyBeanMethods = false)
    static class Labels {
        @Bean
        StaticMessageSource messageSource() {
            StaticMessageSource messages = new StaticMessageSource();
            messages.addMessage("page.prev", Locale.ENGLISH, "Previous");
            messages.addMessage("page.next", Locale.ENGLISH, "Next");
            return messages;
        }
    }

    private final AnnotationConfigWebApplicationContext context = new AnnotationConfigWebApplicationContext();
    private final LocaleContext originalLocale = LocaleContextHolder.getLocaleContext();
    private EgovKrdsPaginationRenderer renderer;

    @Before
    public void setUp() {
        LocaleContextHolder.setLocale(Locale.KOREAN);
        context.setServletContext(new MockServletContext());
        context.register(Labels.class, EgovKrdsPaginationRenderer.class);
        context.refresh();
        renderer = context.getBean(EgovKrdsPaginationRenderer.class);
    }

    @After
    public void tearDown() {
        LocaleContextHolder.setLocaleContext(originalLocale);
        context.close();
    }

    private String render(int current) {
        PaginationInfo pages = new PaginationInfo();
        pages.setRecordCountPerPage(10);
        pages.setPageSize(5);
        pages.setTotalRecordCount(121);
        pages.setCurrentPageNo(current);
        return renderer.renderPagination(pages, "go");
    }

    @Test
    public void firstAndLastPagesDisableOppositeLinksAndFollowLocaleChanges() {
        String first = render(1);
        assertTrue(first, first.contains("prev disabled\">이전</span>"));
        assertTrue(first, first.contains("go(2)\" class=\"page-navi next\" href=\"#\">다음</a>"));

        LocaleContextHolder.setLocale(Locale.ENGLISH);
        String last = render(13);
        assertTrue(last, last.contains("go(12)\" class=\"page-navi prev\" href=\"#\">Previous</a>"));
        assertTrue(last, last.contains("next disabled\">Next</span>"));
    }

    @Test
    public void middleWindowKeepsBothEndsAndHighlightsCurrentPage() {
        String html = render(7);
        assertEquals(2, StringUtils.countOccurrencesOf(html, "link-dot"));
        assertTrue(html, html.contains("page-link active\" href=\"#\">7</a>"));
        for (int page : new int[] {1, 5, 6, 8, 9, 13}) {
            assertTrue(html, html.contains("go(" + page + ")\" class=\"page-link\""));
        }
        assertFalse(html, html.contains("go(4)"));
        assertFalse(html, html.contains("go(10)"));
    }
}
