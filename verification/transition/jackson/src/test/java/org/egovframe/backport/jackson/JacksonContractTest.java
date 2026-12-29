package org.egovframe.backport.jackson;

import java.net.URI;
import java.time.OffsetDateTime;
import java.util.List;
import java.util.Map;

import org.egovframe.rte.fdl.cmmn.exception.EgovBizException;
import org.egovframe.rte.fdl.cmmn.exception.EgovErrorMessage;
import org.egovframe.rte.ptl.mvc.bind.exception.EgovRestExceptionHandler;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.SpringBootVersion;
import org.springframework.boot.autoconfigure.EnableAutoConfiguration;
import org.springframework.boot.autoconfigure.condition.ConditionalOnProperty;
import org.springframework.context.annotation.Configuration;
import org.springframework.context.annotation.Import;
import org.springframework.core.MethodParameter;
import org.springframework.core.SpringVersion;
import org.springframework.http.MediaType;
import org.springframework.http.ProblemDetail;
import org.springframework.http.converter.HttpMessageConverter;
import org.springframework.http.server.ServerHttpRequest;
import org.springframework.http.server.ServerHttpResponse;
import org.springframework.mock.web.MockHttpServletResponse;
import org.springframework.test.context.TestPropertySource;
import org.springframework.test.context.junit.jupiter.web.SpringJUnitWebConfig;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.web.servlet.setup.MockMvcBuilders;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.bind.annotation.RestControllerAdvice;
import org.springframework.web.context.WebApplicationContext;
import org.springframework.web.servlet.mvc.method.annotation.RequestMappingHandlerAdapter;
import org.springframework.web.servlet.mvc.method.annotation.ResponseBodyAdvice;
import tools.jackson.databind.ObjectMapper;

import static java.nio.charset.StandardCharsets.UTF_8;
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertInstanceOf;
import static org.junit.jupiter.api.Assertions.assertTrue;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;

@SpringJUnitWebConfig(JacksonContractTest.App.class)
@TestPropertySource(properties = "spring.jackson.property-naming-strategy=SNAKE_CASE")
class JacksonContractTest {
    @Configuration(proxyBeanMethods = false)
    @EnableAutoConfiguration
    @Import({Items.class, Advice.class, ExplicitProblemType.class})
    static class App {}

    @RestControllerAdvice
    static class Advice extends EgovRestExceptionHandler {}

    // 기존 소비자가 type 필드를 요구할 때만 사용하는 별도 앱 설정. Beta-2 처리기는 바꾸지 않는다.
    @RestControllerAdvice
    @ConditionalOnProperty(name = "trial.explicit-type", havingValue = "true")
    static class ExplicitProblemType implements ResponseBodyAdvice<Object> {
        @Override
        public boolean supports(MethodParameter method, Class<? extends HttpMessageConverter<?>> converter) {
            return EgovRestExceptionHandler.class.isAssignableFrom(method.getContainingClass());
        }

        @Override
        public Object beforeBodyWrite(Object body, MethodParameter method, MediaType mediaType,
                Class<? extends HttpMessageConverter<?>> converter, ServerHttpRequest request, ServerHttpResponse response) {
            if (body instanceof ProblemDetail problem && problem.getType() == null) {
                problem.setType(URI.create("about:blank"));
            }
            return body;
        }
    }

    record Item(String officeName, List<String> forms) {}
    record Receipt(String officeName, int formCount) {}

    @RestController
    static class Items {
        @PostMapping("/items")
        Receipt submit(@RequestBody Item item) throws EgovBizException {
            if (item.forms().isEmpty()) {
                throw new EgovBizException(new EgovErrorMessage("forms.required", "신청서를 선택하세요.",
                        "서버용 사유", "내부 처리 절차"), null);
            }
            return new Receipt(item.officeName(), item.forms().size());
        }
    }

    @Autowired ObjectMapper mapper;
    @Autowired WebApplicationContext context;
    private MockMvc mvc;

    @BeforeEach
    void requireSelectedCodec() {
        String boot = System.getProperty("boot.version");
        assertEquals(boot, SpringBootVersion.getVersion());
        String converter = switch (boot) {
            case "3.5.16" -> {
                assertEquals("6.2.19", SpringVersion.getVersion());
                assertEquals("com.fasterxml.jackson.databind.ObjectMapper", ObjectMapper.class.getName());
                assertEquals("2.21.4", mapper.version().toString());
                yield "MappingJackson2HttpMessageConverter";
            }
            case "4.1.4" -> {
                assertEquals("7.0.12", SpringVersion.getVersion());
                assertEquals("tools.jackson.databind.ObjectMapper", ObjectMapper.class.getName());
                assertEquals("3.1.9", mapper.version().toString());
                yield "JacksonJsonHttpMessageConverter";
            }
            default -> throw new AssertionError("비교 대상이 아닌 Boot 버전: " + boot);
        };
        var converters = context.getBean(RequestMappingHandlerAdapter.class).getMessageConverters();
        String expected = "org.springframework.http.converter.json." + converter;
        assertEquals(expected, converters.stream().filter(c -> c.canRead(Item.class, MediaType.APPLICATION_JSON))
                .findFirst().orElseThrow().getClass().getName());
        assertEquals(expected, converters.stream().filter(c -> c.canWrite(Receipt.class, MediaType.APPLICATION_JSON))
                .findFirst().orElseThrow().getClass().getName());
        assertEquals(expected, converters.stream().filter(c -> c.canWrite(ProblemDetail.class, MediaType.APPLICATION_PROBLEM_JSON))
                .findFirst().orElseThrow().getClass().getName());
        mvc = MockMvcBuilders.webAppContextSetup(context).build();
    }

    @Test
    void bootMapperRoundTripsKoreanFormsAsUtf8() throws Exception {
        var forms = List.of("전입 신고서", "성명 변경 \"신청서\"\n사본");
        var item = new Item("서울 민원실", forms);
        byte[] bytes = mapper.writeValueAsBytes(item);
        assertEquals(Map.of("office_name", "서울 민원실", "forms", forms), mapper.readValue(bytes, Map.class));
        assertEquals(item, mapper.readValue(bytes, Item.class));
    }

    @Test
    void mvcBindsNamedFieldsAndReturnsAKoreanReceipt() throws Exception {
        var response = submit("""
                {"office_name":"서울 민원실","forms":["전입 신고서","주민등록 등본"]}
                """);
        assertEquals(200, response.getStatus());
        assertEquals("application/json", response.getContentType());
        assertEquals(Map.of("office_name", "서울 민원실", "form_count", 2), json(response));
    }

    @Test
    void malformedJsonHidesInputAndParserDetails() throws Exception {
        var response = submit("{\"office_name\":\"비공개 민원\", \"forms\":[}");
        assertEquals(Map.of("title", "Malformed Request", "detail", "Request body could not be read."),
                problem(response, 400));
    }

    @Test
    void businessErrorKeepsOnlyPublicKoreanMessageAndKey() throws Exception {
        var response = submit("""
                {"office_name":"부산 민원실","forms":[]}
                """);
        assertEquals(Map.of("title", "Business Error", "detail", "신청서를 선택하세요.", "messageKey", "forms.required"),
                problem(response, 400));
    }

    @Test
    void wrongMethodKeepsAllowHeaderAndProblemStatus() throws Exception {
        var response = mvc.perform(get("/items")).andReturn().getResponse();
        assertEquals(Map.of("title", "Method Not Allowed", "detail", "The request method is not supported for this resource."),
                problem(response, 405));
        assertTrue(response.getHeaders("Allow").stream().anyMatch(value -> value.contains("POST")));
    }

    private MockHttpServletResponse submit(String json) throws Exception {
        return mvc.perform(post("/items").contentType(MediaType.APPLICATION_JSON).content(json.getBytes(UTF_8)))
                .andReturn().getResponse();
    }

    private Map<?, ?> json(MockHttpServletResponse response) throws Exception {
        return mapper.readValue(response.getContentAsByteArray(), Map.class);
    }

    // Beta-2 EgovRestExceptionHandlerStandardErrorTest: timestamp는 최상위 확장, instance는 요청 경로다.
    private Map<?, ?> problem(MockHttpServletResponse response, int status) throws Exception {
        assertEquals(status, response.getStatus());
        assertEquals("application/problem+json", response.getContentType());
        var body = json(response);
        assertEquals(status, body.remove("status"));
        if (SpringVersion.getVersion().startsWith("7.") && !Boolean.getBoolean("trial.explicit-type")) {
            // RFC 9457 §3.1.1: 값 생략과 명시적 null은 같은 JSON 계약이 아니다.
            assertFalse(body.containsKey("type"));
        } else {
            assertEquals("about:blank", body.remove("type"));
        }
        assertEquals("/items", body.remove("instance"));
        OffsetDateTime.parse(assertInstanceOf(String.class, body.remove("timestamp")));
        return body;
    }
}
