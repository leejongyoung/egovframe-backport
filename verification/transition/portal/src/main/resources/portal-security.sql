create table users (user_id varchar(32) primary key, password varchar(128) not null, enabled boolean not null);
create table authorities (
    user_id varchar(32), authority varchar(32) not null,
    foreign key (user_id) references users (user_id)
);
-- 신청자와 승인자 사이에는 역할 상속이 없다.
create table roles_hierarchy (child_role varchar(32), parent_role varchar(32));
create table secured_resources (resource_id int primary key, resource_type varchar(16), resource_pattern varchar(64), sort_order int);
create table secured_resources_role (
    resource_id int, authority varchar(32) not null,
    foreign key (resource_id) references secured_resources (resource_id)
);

-- 스타터의 RegexRequestMatcher는 쿼리 문자열도 함께 비교한다.
insert into secured_resources values
    (1, 'url', '^/api/apply([?].*)?$', 1),
    (2, 'url', '^/api/approve([?].*)?$', 2),
    (3, 'url', '^/api/users([?].*)?$', 3);
insert into secured_resources_role values
    (1, 'ROLE_EDITOR'),
    (2, 'ROLE_APPROVER'),
    (3, 'ROLE_APPROVER');
