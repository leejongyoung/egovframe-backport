-- 5.1 개발본 DATABASE/postgres의 자료형과 context-idgen.xml의 채번 키.
CREATE TABLE sample (
    id varchar(16) PRIMARY KEY,
    name varchar(50),
    description varchar(200),
    use_yn char(1),
    reg_user varchar(10)
);
CREATE TABLE ids (
    table_name varchar(16) PRIMARY KEY,
    next_id numeric(30) NOT NULL
);

-- 목록이 비면 JSP가 목록 테이블을 렌더링하지 않는다. 초기 글은 이력에서 제외한다.
INSERT INTO sample VALUES ('SAMPLE-00001', '첫 게시글', '목록 확인용 게시글', 'Y', 'eGov');
INSERT INTO ids VALUES ('SAMPLE', 2);

CREATE TABLE sample_audit (
    seq bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    operation text NOT NULL,
    entry sample NOT NULL
);
CREATE FUNCTION record_sample() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    IF TG_OP = 'DELETE' THEN
        INSERT INTO sample_audit (operation, entry) VALUES (TG_OP, OLD);
    ELSE
        INSERT INTO sample_audit (operation, entry) VALUES (TG_OP, NEW);
    END IF;
    RETURN NULL;
END;
$$;
CREATE TRIGGER record_sample AFTER INSERT OR UPDATE OR DELETE ON sample
    FOR EACH ROW EXECUTE FUNCTION record_sample();

-- 롤백은 시퀀스 번호를 되돌리지 않는다. 커밋된 순서대로 세 행씩 묶는다.
CREATE FUNCTION verified_sample(extended boolean) RETURNS text LANGUAGE sql AS $$
WITH history AS (
    SELECT row_number() OVER (ORDER BY seq) AS pos, operation, entry FROM sample_audit
)
SELECT string_agg((i.entry).id, ', ' ORDER BY i.pos)
FROM history i
JOIN history u ON u.pos = i.pos + 1
JOIN history d ON d.pos = i.pos + 2
WHERE (SELECT count(*) FROM history) = CASE WHEN extended THEN 6 ELSE 3 END
  AND i.operation = 'INSERT' AND u.operation = 'UPDATE' AND d.operation = 'DELETE'
  AND ((i.pos = 1 AND (i.entry).id = 'SAMPLE-00002')
       OR (extended AND i.pos = 4 AND (i.entry).id = 'SAMPLE-00012'))
  AND (u.entry).id = (i.entry).id
  AND (i.entry).reg_user = (u.entry).reg_user
  AND (i.entry).name <> (u.entry).name
  AND (i.entry).description <> (u.entry).description
  AND (i.entry).use_yn = 'Y' AND (u.entry).use_yn = 'N'
  AND d.entry = u.entry
  -- 확장 모드는 board.py가 실제로 보낸 한글도 양쪽 이력에서 대조한다.
  AND (NOT extended OR (
      (i.entry).name = '검증용 게시글 ' || (i.entry).reg_user
      AND (u.entry).name = '수정한 검증 게시글 ' || (u.entry).reg_user
      AND (i.entry).description = '등록한 게시글의 내용을 다시 조회합니다.'
      AND (u.entry).description = '수정한 제목과 본문, 사용 여부를 다시 조회합니다.'
  ))
  AND (SELECT count(*) FROM sample) = 1
  AND EXISTS (SELECT FROM sample WHERE id = 'SAMPLE-00001'
              AND (NOT extended OR (name = '첫 게시글' AND description = '목록 확인용 게시글'
                                    AND use_yn = 'Y' AND reg_user = 'eGov')))
  AND EXISTS (SELECT FROM ids WHERE table_name = 'SAMPLE'
              AND next_id = CASE WHEN extended THEN 22 ELSE 12 END)
HAVING count(*) = CASE WHEN extended THEN 2 ELSE 1 END;
$$;

-- 별도 psql 트랜잭션에서만 실행한다. 호출자가 마지막에 시험 글과 그 이력을 롤백한다.
CREATE PROCEDURE probe_sample() LANGUAGE plpgsql AS $$
BEGIN
    INSERT INTO sample VALUES ('ROLLBACK-PROBE', repeat('한', 50), repeat('글', 200), 'Y', repeat('김', 10));
    IF current_setting('server_encoding') <> 'UTF8' OR NOT EXISTS (
        SELECT FROM sample WHERE id = 'ROLLBACK-PROBE'
        AND name = repeat(U&'\D55C', 50) AND description = repeat(U&'\AE00', 200)
        AND reg_user = repeat(U&'\AE40', 10)
    ) THEN
        RAISE EXCEPTION '한글 UTF-8 경계값 저장 불일치';
    END IF;

    BEGIN
        UPDATE sample SET use_yn = 'N' WHERE id = 'ROLLBACK-PROBE';
        INSERT INTO sample (id) VALUES ('SAMPLE-00001');
        RAISE EXCEPTION '기본 키 중복이 허용됨';
    EXCEPTION WHEN unique_violation THEN
        IF NOT EXISTS (SELECT FROM sample WHERE id = 'ROLLBACK-PROBE' AND use_yn = 'Y') THEN
            RAISE EXCEPTION '중복 키 오류 이전 수정이 취소되지 않음';
        END IF;
    END;

    BEGIN
        UPDATE sample SET name = repeat('한', 51) WHERE id = 'ROLLBACK-PROBE';
        RAISE EXCEPTION '제목 51자가 허용됨';
    EXCEPTION WHEN string_data_right_truncation THEN
        NULL;
    END;

    IF (SELECT count(*) FROM sample_audit WHERE (entry).id = 'ROLLBACK-PROBE') <> 1 THEN
        RAISE EXCEPTION '시험 글의 등록 이력만 남아야 함';
    END IF;
END;
$$;
