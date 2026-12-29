package org.egovframe.backport;

import egovframework.example.cmmn.web.EgovImgPaginationRenderer;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;
import java.util.regex.Matcher;
import java.util.regex.Pattern;
import org.egovframe.rte.ptl.mvc.tags.ui.pagination.PaginationInfo;
import org.junit.Test;
import org.springframework.mock.web.MockServletContext;
import org.springframework.web.context.support.AnnotationConfigWebApplicationContext;

import static org.junit.Assert.assertEquals;
import static org.junit.Assert.assertFalse;
import static org.junit.Assert.assertTrue;

public class ImagePaginationTest {
    private String render(int records, int current) {
        PaginationInfo pages = new PaginationInfo();
        pages.setRecordCountPerPage(10);
        pages.setPageSize(5);
        pages.setTotalRecordCount(records);
        pages.setCurrentPageNo(current);

        MockServletContext servlet = new MockServletContext();
        servlet.setContextPath("/board");
        try (AnnotationConfigWebApplicationContext context = new AnnotationConfigWebApplicationContext()) {
            context.setServletContext(servlet);
            context.register(EgovImgPaginationRenderer.class);
            context.refresh();
            return context.getBean(EgovImgPaginationRenderer.class).renderPagination(pages, "go");
        }
    }

    @Test
    public void onePageHasNoNavigation() {
        String html = render(10, 1);
        assertTrue(html, html.contains("<strong>1</strong>"));
        assertFalse(html, html.contains("<a "));
        assertFalse(html, html.contains("/images/"));
    }

    @Test
    public void middleBlockLinksToAdjacentBlocksAndUsesServletContext() {
        String html = render(121, 7);
        assertTrue(html, html.contains("<strong>7</strong>"));
        for (String button : Arrays.asList("pre10", "pre1", "next1", "next10")) {
            assertTrue(html, html.contains("/board/images/egovframework/cmmn/btn_page_" + button + ".gif"));
        }
        Matcher links = Pattern.compile("go\\((\\d+)\\)").matcher(html);
        List<Integer> targets = new ArrayList<>();
        while (links.find()) {
            targets.add(Integer.valueOf(links.group(1)));
        }
        assertEquals(Arrays.asList(1, 5, 6, 8, 9, 10, 11, 13), targets);
    }
}
