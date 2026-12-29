alter table work_request add column request_key varchar(64);
alter table work_request add constraint work_request_key unique (applicant, request_key);

create table work_attachment (
    request_id bigint primary key,
    filename varchar(150) not null,
    content blob not null,
    foreign key (request_id) references work_request (id)
);

create table work_audit (
    id bigint generated always as identity primary key,
    request_id bigint not null,
    actor varchar(64) not null,
    action varchar(24) not null,
    created_at timestamp default current_timestamp not null,
    foreign key (request_id) references work_request (id)
);

create table work_summary (
    report_day date primary key,
    pending_count bigint not null,
    approved_count bigint not null
);
