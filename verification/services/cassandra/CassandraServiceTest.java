package org.egovframe.backport;

import java.time.Duration;

import org.egovframe.rte.psl.reactive.cassandra.connect.EgovCassandraConfiguration;
import org.egovframe.rte.psl.reactive.cassandra.repository.EgovCassandraRepository;
import org.junit.jupiter.api.AfterAll;
import org.junit.jupiter.api.BeforeAll;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.Timeout;
import org.springframework.data.cassandra.ReactiveSession;
import org.springframework.data.cassandra.core.cql.PrimaryKeyType;
import org.springframework.data.cassandra.core.mapping.PrimaryKeyColumn;
import org.springframework.data.cassandra.core.mapping.Table;
import org.springframework.data.cassandra.core.query.Query;
import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;

import static org.springframework.data.cassandra.core.query.Criteria.where;
import static org.springframework.data.cassandra.core.query.Query.query;

@Timeout(45)
class CassandraServiceTest {
    private static final Duration LIMIT = Duration.ofSeconds(10);
    private static ReactiveSession session;
    private static EgovCassandraRepository<Post> posts;

    @Table("posts")
    record Post(@PrimaryKeyColumn(ordinal = 0, type = PrimaryKeyType.PARTITIONED) String board,
                @PrimaryKeyColumn(ordinal = 1, type = PrimaryKeyType.CLUSTERED) int number,
                String title) {}

    @BeforeAll
    static void connect() {
        EgovCassandraConfiguration config = new EgovCassandraConfiguration();
        config.setContactPoint("127.0.0.1");
        config.setPort(Integer.parseInt(System.getProperty("cassandra.port")));
        config.setDataCenterName("datacenter1");
        config.setKeyspaceName("egov_service");
        session = config.reactiveSession();
        posts = new EgovCassandraRepository<>(session);
    }

    @AfterAll
    static void close() {
        if (session != null) {
            session.close();
        }
    }

    private static Mono<Post> read(Post post) {
        Query key = query(where("board").is(post.board()), where("number").is(post.number()));
        return posts.selectOneData(key, Post.class);
    }

    @Test
    void persistsEditsAndDeletion() {
        Post original = new Post("notice", 1, "첫 공지");
        Post edited = new Post("notice", 1, "수정된 공지");
        StepVerifier.create(posts.insertData(original).then(read(original)))
                .expectNext(original).expectComplete().verify(LIMIT);
        StepVerifier.create(posts.updateData(edited).then(read(original)))
                .expectNext(edited).expectComplete().verify(LIMIT);
        StepVerifier.create(posts.deleteData(edited).then(read(edited)))
                .expectComplete().verify(LIMIT);
    }

    @Test
    void deletingOneKeyPreservesItsNeighborsAndOtherPartitions() {
        Post first = new Post("news", 1, "행사");
        Post second = new Post("news", 2, "일정");
        Post other = new Post("archive", 1, "보관");
        Query news = query(where("board").is("news"));
        StepVerifier.create(posts.insertData(second).then(posts.insertData(first))
                        .then(posts.insertData(other)).thenMany(posts.selectAllData(news, Post.class)))
                .expectNext(first, second).expectComplete().verify(LIMIT);
        StepVerifier.create(posts.deleteData(first).then(posts.countData(news, Post.class)))
                .expectNext(1L).expectComplete().verify(LIMIT);
        StepVerifier.create(read(second).concatWith(read(other)))
                .expectNext(second, other).expectComplete().verify(LIMIT);
    }
}
