package org.egovframe.backport;

import java.time.Duration;
import java.util.List;
import com.mongodb.ConnectionString;

import org.egovframe.rte.psl.data.mongodb.repository.EgovMongoDbRepository;
import org.egovframe.rte.psl.reactive.mongodb.repository.EgovReactiveMongoDbRepository;
import org.junit.jupiter.api.AutoClose;
import org.junit.jupiter.api.Test;
import org.springframework.dao.DuplicateKeyException;
import org.springframework.data.annotation.Id;
import org.springframework.data.mongodb.core.SimpleMongoClientDatabaseFactory;
import org.springframework.data.mongodb.core.SimpleReactiveMongoDatabaseFactory;
import org.springframework.data.mongodb.core.mapping.Document;
import org.springframework.data.mongodb.core.query.Query;
import org.springframework.data.mongodb.core.query.Update;
import reactor.test.StepVerifier;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNull;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.springframework.data.mongodb.core.query.Criteria.where;

class MongoServiceTest {
    private static final Duration WAIT = Duration.ofSeconds(20);
    private static final ConnectionString URI = new ConnectionString(
            "mongodb://127.0.0.1:" + Integer.parseInt(System.getenv("MONGODB_TEST_PORT"))
                    + "/verification?directConnection=true&serverSelectionTimeoutMS=15000&socketTimeoutMS=5000");

    @Document("entries")
    record Entry(@Id int id, String title) {}

    @AutoClose("destroy")
    static final SimpleMongoClientDatabaseFactory syncFactory = new SimpleMongoClientDatabaseFactory(URI);
    @AutoClose("destroy")
    static final SimpleReactiveMongoDatabaseFactory reactiveFactory = new SimpleReactiveMongoDatabaseFactory(URI);

    private final EgovMongoDbRepository<Entry> sync = new EgovMongoDbRepository<>(syncFactory);
    private final EgovReactiveMongoDbRepository<Entry> reactive = new EgovReactiveMongoDbRepository<>(reactiveFactory);

    private static Query byId(int id) {
        return Query.query(where("id").is(id));
    }

    @Test
    void syncCrud() {
        Query key = byId(1);
        Entry original = new Entry(1, "동기 등록");
        Entry changed = new Entry(1, "동기 수정");
        sync.insertData(original);
        assertEquals(List.of(original), sync.selectAllData(key, Entry.class));
        assertEquals(original, sync.updateData(key, Update.update("title", changed.title()), Entry.class));
        assertEquals(changed, reactive.selectOneData(key, Entry.class).block(WAIT));
        assertEquals(changed, sync.deleteData(key, Entry.class));
        assertEquals(0L, reactive.countData(key, Entry.class).block(WAIT));
    }

    @Test
    void reactiveCrud() {
        Query key = byId(2);
        Entry original = new Entry(2, "리액티브 등록");
        Entry changed = new Entry(2, "리액티브 수정");
        reactive.insertData(original).block(WAIT);
        StepVerifier.create(reactive.selectAllData(key, Entry.class))
                .expectNext(original).expectComplete().verify(WAIT);
        assertEquals(original, reactive.updateData(key, Update.update("title", changed.title()), Entry.class).block(WAIT));
        assertEquals(changed, sync.selectOneData(key, Entry.class));
        assertEquals(changed, reactive.deleteData(key, Entry.class).block(WAIT));
        assertNull(sync.selectOneData(key, Entry.class));
    }

    @Test
    void syncDuplicate() {
        Entry original = new Entry(3, "동기 원본");
        sync.insertData(original);
        assertThrows(DuplicateKeyException.class, () -> sync.insertData(new Entry(3, "덮어쓰기")));
        assertEquals(original, reactive.selectOneData(byId(3), Entry.class).block(WAIT));
    }

    @Test
    void reactiveDuplicate() {
        Entry original = new Entry(4, "리액티브 원본");
        reactive.insertData(original).block(WAIT);
        StepVerifier.create(reactive.insertData(new Entry(4, "덮어쓰기")))
                .expectError(DuplicateKeyException.class).verify(WAIT);
        assertEquals(1L, sync.countData(byId(4), Entry.class));
        assertEquals(original, sync.selectOneData(byId(4), Entry.class));
    }
}
