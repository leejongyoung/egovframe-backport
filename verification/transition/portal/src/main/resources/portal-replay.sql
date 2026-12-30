-- 전환 중 거부만 하지 않고 기록할 때 쓰는 대기 목록. 재기동 뒤 기록 순서대로 다시 적용한다.
create table pending_request (
    id bigint generated always as identity primary key,
    actor varchar(64) not null,
    action varchar(24) not null,
    title varchar(80),
    request_key varchar(64),
    request_id bigint,
    filename varchar(150),
    content blob,
    created_at timestamp default current_timestamp not null
);