package org.egovframe.backport;

import io.r2dbc.spi.ConnectionFactory;
import io.r2dbc.spi.R2dbcException;
import java.time.Duration;
import java.util.List;
import java.util.Objects;
import org.egovframe.rte.psl.reactive.r2dbc.connect.EgovR2dbcConnectionFactory;
import org.egovframe.rte.psl.reactive.r2dbc.repository.EgovR2dbcRepository;
import org.junit.jupiter.api.Test;
import org.springframework.core.convert.converter.Converter;
import org.springframework.dao.DataIntegrityViolationException;
import org.springframework.data.annotation.Id;
import org.springframework.data.convert.ReadingConverter;
import org.springframework.data.convert.WritingConverter;
import org.springframework.data.r2dbc.convert.MappingR2dbcConverter;
import org.springframework.data.r2dbc.convert.R2dbcCustomConversions;
import org.springframework.data.r2dbc.dialect.PostgresDialect;
import org.springframework.data.r2dbc.mapping.R2dbcMappingContext;
import org.springframework.data.relational.core.mapping.Table;
import org.springframework.data.relational.core.query.Query;
import org.springframework.r2dbc.connection.R2dbcTransactionManager;
import org.springframework.r2dbc.core.DatabaseClient;
import org.springframework.transaction.reactive.TransactionalOperator;
import org.springframework.transaction.support.DefaultTransactionDefinition;
import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertInstanceOf;
import static org.springframework.data.relational.core.query.Criteria.where;
import static org.springframework.transaction.TransactionDefinition.PROPAGATION_NESTED;
import static org.springframework.transaction.TransactionDefinition.PROPAGATION_REQUIRES_NEW;

class R2dbcTransactionTest {
    private static final Duration TIMEOUT = Duration.ofSeconds(15);

    @Table("posts")
    record Post(@Id Long id, String title) {}

    record Title(String text) {}

    @Table("posts")
    record TypedPost(@Id Long id, Title title) {}

    @WritingConverter
    static class WriteTitle implements Converter<Title, String> {
        public String convert(Title title) {
            return "제목:" + title.text();
        }
    }

    @ReadingConverter
    static class ReadTitle implements Converter<String, Title> {
        public Title convert(String value) {
            return new Title(value.substring("제목:".length()));
        }
    }

    private final ConnectionFactory factory = new EgovR2dbcConnectionFactory(
            "r2dbc:postgresql://egov:" + Objects.requireNonNull(System.getenv("EGOV_R2DBC_PASSWORD"))
                    + "@127.0.0.1:5432/postgres").connectionFactory();
    private final EgovR2dbcRepository<Post> posts = new EgovR2dbcRepository<>(factory);
    private final R2dbcTransactionManager manager = new R2dbcTransactionManager(factory);
    private final TransactionalOperator transaction = TransactionalOperator.create(manager);

    private Mono<Post> read(long id) {
        return posts.selectOneData(Query.query(where("id").is(id)), Post.class);
    }

    @Test
    void commitAcrossRepositoryConstructors() {
        var dialect = PostgresDialect.INSTANCE;
        var conversions = R2dbcCustomConversions.of(dialect, List.of(new WriteTitle(), new ReadTitle()));
        var context = new R2dbcMappingContext();
        context.setSimpleTypeHolder(conversions.getSimpleTypeHolder());
        var typed = new EgovR2dbcRepository<TypedPost>(DatabaseClient.create(factory), dialect,
                new MappingR2dbcConverter(context, conversions));
        var created = new TypedPost(10L, new Title("첫 '글'"));
        var updated = new Post(10L, "제목:수정한 글");
        StepVerifier.create(transaction.transactional(Flux.concat(
                        typed.insertData(created), read(10), posts.updateData(updated),
                        typed.selectOneData(Query.query(where("id").is(10L)), TypedPost.class))))
                .expectNext(created, new Post(10L, "제목:첫 '글'"), updated, new TypedPost(10L, new Title("수정한 글")))
                .expectComplete().verify(TIMEOUT);
        StepVerifier.create(read(10)).expectNext(updated).expectComplete().verify(TIMEOUT);
    }

    @Test
    void applicationErrorRestoresUpdateDeleteAndInsert() {
        var changed = new Post(20L, "수정 중");
        var deleted = new Post(21L, "삭제 전");
        var added = new Post(22L, "추가 중");
        var error = new IllegalStateException("저장 취소");
        StepVerifier.create(transaction.transactional(Flux.concat(
                        posts.updateData(changed), posts.deleteData(deleted), posts.insertData(added),
                        read(20), read(21), read(22), Mono.error(error))))
                .expectNext(changed, deleted, added, changed, added)
                .expectErrorMatches(failure -> failure == error).verify(TIMEOUT);
        StepVerifier.create(Flux.concat(read(20), read(21), read(22)))
                .expectNext(new Post(20L, "수정 전"), deleted).expectComplete().verify(TIMEOUT);
    }

    @Test
    void constraintFailureRollsBackAndAllowsNextTransaction() {
        var first = new Post(30L, "취소할 글");
        StepVerifier.create(transaction.transactional(Flux.concat(
                        posts.insertData(first), posts.insertData(new Post(31L, "")))))
                .expectNext(first)
                .expectErrorSatisfies(error -> {
                    var violation = assertInstanceOf(DataIntegrityViolationException.class, error);
                    assertEquals("23514", assertInstanceOf(R2dbcException.class, violation.getCause()).getSqlState());
                }).verify(TIMEOUT);
        var replacement = new Post(30L, "다시 저장");
        StepVerifier.create(transaction.transactional(posts.insertData(replacement)))
                .expectNext(replacement).expectComplete().verify(TIMEOUT);
        StepVerifier.create(Flux.concat(read(30), read(31)))
                .expectNext(replacement).expectComplete().verify(TIMEOUT);
    }

    @Test
    void nestedRollbackPreservesOuterWrites() {
        var nested = TransactionalOperator.create(manager, new DefaultTransactionDefinition(PROPAGATION_NESTED));
        var outer = new Post(40L, "저장점 전");
        var inner = new Post(40L, "저장점 안");
        var last = new Post(41L, "저장점 후");
        StepVerifier.create(transaction.transactional(Flux.concat(
                        posts.insertData(outer),
                        nested.execute(status -> Flux.concat(posts.updateData(inner), read(40))
                                .doOnComplete(status::setRollbackOnly)),
                        read(40), posts.insertData(last))))
                .expectNext(outer, inner, inner, outer, last).expectComplete().verify(TIMEOUT);
        StepVerifier.create(Flux.concat(read(40), read(41)))
                .expectNext(outer, last).expectComplete().verify(TIMEOUT);
    }

    @Test
    void independentCommitSurvivesOuterRollback() {
        var independent = TransactionalOperator.create(manager, new DefaultTransactionDefinition(PROPAGATION_REQUIRES_NEW));
        var outer = new Post(50L, "바깥 글");
        var inner = new Post(51L, "독립 글");
        // 독립 트랜잭션에서는 바깥 미커밋 행이 보이지 않고 복귀 후에는 두 행 모두 보인다.
        StepVerifier.create(transaction.execute(status -> Flux.concat(
                        posts.insertData(outer),
                        independent.transactional(Flux.concat(read(50), posts.insertData(inner))),
                        read(50), read(51)).doOnComplete(status::setRollbackOnly)))
                .expectNext(outer, inner, outer, inner).expectComplete().verify(TIMEOUT);
        StepVerifier.create(Flux.concat(read(50), read(51)))
                .expectNext(inner).expectComplete().verify(TIMEOUT);
    }
}
