package org.egovframe.backport;

import io.r2dbc.spi.ConnectionFactory;
import io.r2dbc.spi.R2dbcException;
import java.time.Duration;
import org.egovframe.rte.psl.reactive.r2dbc.connect.EgovR2dbcConnectionFactory;
import org.egovframe.rte.psl.reactive.r2dbc.repository.EgovR2dbcRepository;
import org.junit.jupiter.api.Test;
import org.springframework.dao.DuplicateKeyException;
import org.springframework.data.annotation.Id;
import org.springframework.data.relational.core.mapping.Table;
import org.springframework.data.relational.core.query.Query;
import org.springframework.r2dbc.connection.R2dbcTransactionManager;
import org.springframework.transaction.reactive.TransactionalOperator;
import reactor.core.publisher.Flux;
import reactor.test.StepVerifier;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertInstanceOf;
import static org.springframework.data.relational.core.query.Criteria.where;

class R2dbcServiceTest {
    private static final Duration TIMEOUT = Duration.ofSeconds(15);

    @Table("posts")
    record Post(@Id Long id, String title) {}

    private final ConnectionFactory factory = new EgovR2dbcConnectionFactory(
            "r2dbc:postgresql://egov:" + System.getenv("EGOV_R2DBC_PASSWORD")
                    + "@127.0.0.1:" + System.getProperty("r2dbc.port") + "/postgres").connectionFactory();
    private final EgovR2dbcRepository<Post> posts = new EgovR2dbcRepository<>(factory);
    private final TransactionalOperator transaction = TransactionalOperator.create(new R2dbcTransactionManager(factory));

    @Test
    void commitCrud() {
        Post created = new Post(2L, "새 글");
        Post updated = new Post(2L, "수정한 '한글' 글");
        Post temporary = new Post(3L, "삭제할 글");
        StepVerifier.create(transaction.transactional(Flux.concat(
                        posts.insertData(created),
                        posts.selectOneData(Query.query(where("id").is(2L)), Post.class),
                        posts.updateData(updated),
                        posts.insertData(temporary),
                        posts.deleteData(temporary))))
                .expectNext(created, created, updated, temporary, temporary)
                .expectComplete().verify(TIMEOUT);

        // 트랜잭션 밖의 새 연결에서 수정과 삭제를 함께 확인한다.
        StepVerifier.create(posts.selectAllData(Query.query(where("id").greaterThan(1L)), Post.class))
                .expectNext(updated).expectComplete().verify(TIMEOUT);
    }

    @Test
    void rollbackOnDuplicateKey() {
        Query first = Query.query(where("id").is(1L));
        Post changed = new Post(1L, "취소할 수정");
        StepVerifier.create(transaction.transactional(Flux.concat(
                        posts.updateData(changed),
                        posts.selectOneData(first, Post.class),
                        posts.insertData(new Post(1L, "중복 키")))))
                .expectNext(changed, changed)
                .expectErrorSatisfies(error -> {
                    DuplicateKeyException duplicate = assertInstanceOf(DuplicateKeyException.class, error);
                    assertEquals("23505", assertInstanceOf(R2dbcException.class, duplicate.getCause()).getSqlState());
                }).verify(TIMEOUT);

        StepVerifier.create(posts.selectOneData(first, Post.class))
                .expectNext(new Post(1L, "원본")).expectComplete().verify(TIMEOUT);
    }
}
