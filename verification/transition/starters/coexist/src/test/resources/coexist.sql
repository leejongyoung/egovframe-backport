create table users (user_id varchar(32) primary key, password varchar(128) not null, enabled boolean not null);
create table authorities (user_id varchar(32) references users, authority varchar(32) not null);
create table roles_hierarchy (child_role varchar(32), parent_role varchar(32));
create table secured_resources (resource_id int primary key, resource_type varchar(16), resource_pattern varchar(64), sort_order int);
create table secured_resources_role (resource_id int references secured_resources, authority varchar(32) not null);
create table access_routes (user_id varchar(32), role_id varchar(32), route varchar(64));

insert into roles_hierarchy values ('ROLE_EDITOR', 'ROLE_READER');
insert into secured_resources values (1, 'url', '/draft', 1);
insert into secured_resources_role values (1, 'ROLE_READER');
insert into access_routes values ('민원실', 'ROLE_READ', '/records/**');
