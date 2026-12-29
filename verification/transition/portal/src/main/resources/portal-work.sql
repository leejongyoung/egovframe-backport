create table work_request (
    id bigint generated always as identity primary key,
    applicant varchar(64) not null,
    title varchar(80) not null check (char_length(trim(title)) > 0),
    status varchar(16) default 'PENDING' not null,
    approved_by varchar(64),
    check ((status = 'PENDING' and approved_by is null)
        or (status = 'APPROVED' and approved_by is not null))
);

create index work_request_applicant on work_request (applicant, id);

insert into work_request (applicant, title, status, approved_by) values
    ('editor', '민원실 무인 발급기 점검 일정 게시', 'APPROVED', 'approver'),
    ('editor', '주민센터 프로그램 신청서 양식 교체', 'APPROVED', 'approver'),
    ('editor', '공공시설 대관 안내에 주차 정보 추가', 'PENDING', null),
    ('editor', '작은도서관 겨울방학 운영 시간 변경', 'APPROVED', 'approver'),
    ('editor', '폭설 대비 제설함 위치 안내도 갱신', 'PENDING', null);

create table portal_schema (version int primary key);
insert into portal_schema (version) values (1);
