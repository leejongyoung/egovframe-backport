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

-- 수정된 글과 삭제 직전 글은 모든 열이 같아야 한다. 채번 블록 크기는 10이다.
CREATE VIEW verified_sample AS
SELECT (i.entry).id AS id
FROM sample_audit i
JOIN sample_audit u ON u.seq > i.seq
JOIN sample_audit d ON d.seq > u.seq
WHERE (SELECT count(*) FROM sample_audit) = 3
  AND i.operation = 'INSERT' AND u.operation = 'UPDATE' AND d.operation = 'DELETE'
  AND (i.entry).id = 'SAMPLE-00002' AND (u.entry).id = (i.entry).id
  AND (i.entry).reg_user = (u.entry).reg_user
  AND (i.entry).name <> (u.entry).name
  AND (i.entry).description <> (u.entry).description
  AND (i.entry).use_yn = 'Y' AND (u.entry).use_yn = 'N'
  AND d.entry = u.entry
  AND (SELECT count(*) FROM sample) = 1
  AND EXISTS (SELECT FROM sample WHERE id = 'SAMPLE-00001')
  AND EXISTS (SELECT FROM ids WHERE table_name = 'SAMPLE' AND next_id = 12);
