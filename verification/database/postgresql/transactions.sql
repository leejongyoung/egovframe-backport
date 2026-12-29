-- web.sql을 적용한 새 DB에서 실행한다. NULL도 실패로 처리한다.
CREATE FUNCTION expect(ok boolean, reason text) RETURNS void LANGUAGE plpgsql AS $$
BEGIN
    IF ok IS NOT TRUE THEN
        RAISE EXCEPTION '%', reason;
    END IF;
END;
$$;

CREATE FUNCTION initial_board() RETURNS boolean LANGUAGE sql AS $$
    SELECT (SELECT count(*) FROM sample) = 1
       AND EXISTS (SELECT FROM sample WHERE id = 'SAMPLE-00001' AND name = '첫 게시글'
                   AND description = '목록 확인용 게시글' AND use_yn = 'Y' AND reg_user = 'eGov')
       AND (SELECT next_id FROM ids WHERE table_name = 'SAMPLE') = 2
       AND NOT EXISTS (SELECT FROM sample_audit);
$$;

SHOW server_version \gset
\echo PostgreSQL :server_version
BEGIN;
CALL probe_sample();
DELETE FROM sample WHERE id = 'SAMPLE-00001';
UPDATE ids SET next_id = next_id + 10 WHERE table_name = 'SAMPLE';
SELECT expect((SELECT id FROM sample) = 'ROLLBACK-PROBE'
              AND (SELECT next_id FROM ids) = 12
              AND (SELECT count(*) FROM sample_audit) = 2, '전체 롤백 전 변경 누락');
ROLLBACK;
\connect -
SELECT expect(initial_board(), '롤백 후 초기 글·채번·이력 불일치');
\echo 1/5 한글 경계값·제약 오류·전체 롤백 통과

-- 쓰기 트랜잭션이 열린 동안 별도 연결에서만 호출한다.
CREATE FUNCTION observe_board() RETURNS text LANGUAGE plpgsql AS $$
BEGIN
    PERFORM expect(initial_board(), '커밋 전 변경이 다른 연결에 노출됨');
    BEGIN
        PERFORM FROM ids WHERE table_name = 'SAMPLE' FOR UPDATE NOWAIT;
        RAISE EXCEPTION '다른 연결이 채번 잠금을 획득함';
    EXCEPTION WHEN lock_not_available THEN
        RETURN SQLSTATE;
    END;
END;
$$;

BEGIN;
UPDATE ids SET next_id = next_id + 10 WHERE table_name = 'SAMPLE';
INSERT INTO sample VALUES ('SAMPLE-00002', '둘째 게시글', '등록한 내용', 'Y', '김하늘');
\set observed `psql -XqAtw -v ON_ERROR_STOP=1 -c 'SELECT observe_board()'`
SELECT expect(NOT :SHELL_ERROR AND :'observed' = '55P03', '채번 동시 접근 결과 불일치');
\echo 2/5 미커밋 변경 격리·NOWAIT 잠금 충돌 통과

SAVEPOINT draft;
UPDATE sample SET name = '임시 게시글' WHERE id = 'SAMPLE-00002';
INSERT INTO sample VALUES ('SAMPLE-00003', '임시 메모', '제외 대상', 'N', '김하늘');
PREPARE page(text, integer, integer) AS
    SELECT id, name FROM sample WHERE name LIKE '%' || $1 || '%'
    ORDER BY id DESC LIMIT $2 OFFSET $3;
EXECUTE page('게시글', 1, 0) \gset first_
EXECUTE page('게시글', 1, 1) \gset second_
SELECT expect(:'first_id' = 'SAMPLE-00002' AND :'first_name' = '임시 게시글'
              AND :'second_id' = 'SAMPLE-00001' AND :'second_name' = '첫 게시글',
              '제목 검색·페이지 순서 불일치');
\echo 3/5 한글 검색·역순 페이지 조회 통과

SELECT expect((SELECT count(*) FROM sample_audit) = 3, '저장점 이후 변경 이력 누락');
ROLLBACK TO SAVEPOINT draft;
RELEASE SAVEPOINT draft;
COMMIT;
\connect -
SELECT expect((SELECT next_id FROM ids) = 12 AND (SELECT count(*) FROM sample) = 2
              AND (SELECT count(*) FROM sample_audit) = 1
              AND EXISTS (SELECT FROM sample s JOIN sample_audit a ON a.entry = s
                          WHERE a.operation = 'INSERT' AND s.id = 'SAMPLE-00002'
                            AND s.name = '둘째 게시글' AND s.description = '등록한 내용'
                            AND s.use_yn = 'Y' AND s.reg_user = '김하늘'),
              '저장점 롤백 후 커밋된 글·채번·이력 불일치');
\echo 4/5 저장점 부분 롤백·바깥 커밋 통과

BEGIN ISOLATION LEVEL REPEATABLE READ;
SELECT expect((SELECT name FROM sample WHERE id = 'SAMPLE-00002') = '둘째 게시글', '첫 조회 불일치');
\set changed `psql -XqAtw -v ON_ERROR_STOP=1 -c "UPDATE sample SET name = '수정한 게시글', description = '수정한 내용', use_yn = 'N' WHERE id = 'SAMPLE-00002' RETURNING id"`
SELECT expect(NOT :SHELL_ERROR AND :'changed' = 'SAMPLE-00002', '다른 연결의 수정 실패');
SELECT expect((SELECT name FROM sample WHERE id = 'SAMPLE-00002') = '둘째 게시글'
              AND (SELECT count(*) FROM sample_audit) = 1, '반복 조회에서 미리 변경됨');
COMMIT;
SELECT expect(EXISTS (SELECT FROM sample WHERE id = 'SAMPLE-00002' AND name = '수정한 게시글'
                      AND description = '수정한 내용' AND use_yn = 'N'), '커밋한 수정 결과 누락');
DELETE FROM sample WHERE id = 'SAMPLE-00002';
\connect -
SELECT expect(verified_sample(false) = 'SAMPLE-00002', '최종 게시글 이력 불일치');
\echo 5/5 REPEATABLE READ·최종 변경 이력 통과
