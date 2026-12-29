package org.egovframe.backport;

import java.time.LocalTime;

import org.junit.Test;
import org.springframework.format.annotation.DateTimeFormat;
import org.springframework.http.HttpHeaders;
import org.springframework.http.MediaType;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.web.servlet.setup.MockMvcBuilders;
import org.springframework.web.bind.MissingServletRequestParameterException;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.method.annotation.MethodArgumentTypeMismatchException;

import static java.nio.charset.StandardCharsets.UTF_8;
import static org.junit.Assert.assertEquals;
import static org.junit.Assert.assertTrue;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.content;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.header;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

/** 서블릿 컨테이너 없이 DispatcherServlet을 통해 방문 시간 조회 요청을 처리한다. */
public class MvcTest {
    private static final String SLOT = "/visits/{district}?office={office}&start={start}";
    private static final MockMvc MVC = MockMvcBuilders.standaloneSetup(new VisitController())
            .defaultRequest(get("/").characterEncoding(UTF_8))
            .build();

    @Test
    public void koreanPathAndQueryProduceTheHalfHourVisitWindowInUtf8() throws Exception {
        MVC.perform(get(SLOT, "종로구", "통합 민원실", "09:45"))
                .andExpect(status().isOk())
                .andExpect(content().contentType(new MediaType("text", "plain", UTF_8)))
                .andExpect(content().string("종로구 통합 민원실 방문 시간: 09:45 ~ 10:15"));
    }

    @Test
    public void missingOfficeIsReportedAsARequiredParameter() throws Exception {
        Exception error = MVC.perform(get("/visits/{district}?start=09:45", "종로구"))
                .andExpect(status().isBadRequest())
                .andReturn().getResolvedException();
        assertTrue(error instanceof MissingServletRequestParameterException);
        assertEquals("office", ((MissingServletRequestParameterException) error).getParameterName());
    }

    @Test
    public void invalidTimeIsReportedAsAConversionError() throws Exception {
        Exception error = MVC.perform(get(SLOT, "종로구", "통합 민원실", "09:75"))
                .andExpect(status().isBadRequest())
                .andReturn().getResolvedException();
        assertTrue(error instanceof MethodArgumentTypeMismatchException);
        assertEquals("start", ((MethodArgumentTypeMismatchException) error).getName());
    }

    @Test
    public void postingToTheLookupReturnsTheAllowedMethod() throws Exception {
        MVC.perform(post(SLOT, "종로구", "통합 민원실", "09:45"))
                .andExpect(status().isMethodNotAllowed())
                .andExpect(header().string(HttpHeaders.ALLOW, "GET"));
    }

    @Test
    public void jsonOnlyRequestDoesNotReceivePlainText() throws Exception {
        MVC.perform(get(SLOT, "종로구", "통합 민원실", "09:45").accept(MediaType.APPLICATION_JSON))
                .andExpect(status().isNotAcceptable());
    }

    @RestController
    public static final class VisitController {
        @GetMapping(path = "/visits/{district}", produces = "text/plain;charset=UTF-8")
        public String window(@PathVariable("district") String district, @RequestParam("office") String office,
                @RequestParam("start") @DateTimeFormat(iso = DateTimeFormat.ISO.TIME) LocalTime start) {
            return district + " " + office + " 방문 시간: " + start + " ~ " + start.plusMinutes(30);
        }
    }
}
