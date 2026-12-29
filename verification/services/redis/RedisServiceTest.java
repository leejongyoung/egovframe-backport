package org.egovframe.backport;

import io.lettuce.core.RedisCommandExecutionException;
import org.egovframe.rte.psl.reactive.redis.connect.EgovRedisConfiguration;
import org.egovframe.rte.psl.reactive.redis.repository.EgovRedisRepository;
import org.junit.jupiter.api.AfterAll;
import org.junit.jupiter.api.BeforeAll;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.TestInstance;
import org.springframework.context.support.GenericApplicationContext;
import org.springframework.core.NestedExceptionUtils;
import org.springframework.dao.DataAccessException;
import org.springframework.data.redis.connection.ReactiveRedisConnectionFactory;
import org.springframework.data.redis.serializer.RedisSerializationContext;
import reactor.core.publisher.Mono;

import java.time.Duration;
import java.util.List;
import java.util.Objects;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertInstanceOf;
import static org.junit.jupiter.api.Assertions.assertNull;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;

@TestInstance(TestInstance.Lifecycle.PER_CLASS)
class RedisServiceTest {
    private final GenericApplicationContext context = new GenericApplicationContext();
    private final String probe = Objects.requireNonNull(System.getProperty("redis.probe"));
    private EgovRedisRepository<String> redis;

    @BeforeAll
    void connect() {
        var config = new EgovRedisConfiguration("127.0.0.1", Integer.parseInt(System.getProperty("redis.port")),
                System.getenv("EGOV_REDIS_PASSWORD"));
        context.registerBean(ReactiveRedisConnectionFactory.class, config::reactiveRedisConnectionFactory);
        context.refresh();
        redis = new EgovRedisRepository<>(context.getBean(ReactiveRedisConnectionFactory.class),
                RedisSerializationContext.string());
        // 컨테이너 안에서 redis-cli로 심은 실행 식별자를 확인한 뒤에만 쓴다.
        assertEquals(probe, await(redis.getValue("phase9:probe")));
    }

    @AfterAll
    void close() {
        context.close();
    }

    private static <T> T await(Mono<T> result) {
        return result.block(Duration.ofSeconds(10));
    }

    @Test
    void conditionalWritesPreserveValueAndExpirationUntilReplaced() {
        String key = "phase9:게시글";
        Duration lifetime = Duration.ofMinutes(5);
        assertFalse(await(redis.setValueIfPresent(key, "없는 글")));
        assertTrue(await(redis.setValueIfAbsent(key, "초안", lifetime)));
        assertFalse(await(redis.setValueIfAbsent(key, "중복")));
        Duration remaining = await(redis.getExpireValue(key));
        assertTrue(remaining.compareTo(Duration.ZERO) > 0 && remaining.compareTo(lifetime) <= 0);
        assertEquals("초안", await(redis.getAndSetValue(key, "수정")));
        assertEquals("수정", await(redis.getValue(key)));
        assertEquals(1L, await(redis.deleteKeyValue(key)));
        assertEquals(0L, await(redis.deleteKeyValue(key)));
        assertNull(await(redis.getValue(key)));
        assertTrue(await(redis.setValueIfPresent("phase9:probe", "확인:" + probe)));
    }

    @Test
    void listUpdatesByIndexAndRemovesAllMatchingEntries() {
        String key = "phase9:목록";
        assertEquals(1L, await(redis.insertData(key, "중복")));
        assertEquals(2L, await(redis.insertData(key, "원본")));
        assertEquals(List.of("원본", "중복"), await(redis.selectData(key).collectList()));
        assertEquals(3L, await(redis.insertData(key, "중복")));
        assertEquals(1L, await(redis.findIndex(key, "원본")));
        assertTrue(await(redis.updateData(key, 1, "수정")));
        assertEquals(2L, await(redis.deleteData(key, "중복")));
        assertEquals(List.of("수정"), await(redis.selectData(key).collectList()));
        assertTrue(await(redis.deleteAllData(key)));
        assertEquals(0L, await(redis.countData(key)));
    }

    @Test
    void listWriteToStringReturnsWrongTypeAndKeepsOriginalValue() {
        String key = "phase9:오류";
        assertTrue(await(redis.setValue(key, "유지")));
        DataAccessException failure = assertThrows(DataAccessException.class,
                () -> await(redis.insertData(key, "목록 항목")));
        var cause = assertInstanceOf(RedisCommandExecutionException.class,
                NestedExceptionUtils.getMostSpecificCause(failure));
        assertTrue(cause.getMessage().startsWith("WRONGTYPE"), cause::getMessage);
        assertEquals("유지", await(redis.getValue(key)));
        assertEquals(1L, await(redis.deleteKeyValue(key)));
    }
}
