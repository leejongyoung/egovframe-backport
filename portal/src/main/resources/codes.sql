create table if not exists COMTCCMMNDETAILCODE (
    CODE_ID varchar(30) not null,
    CODE varchar(30) not null,
    CODE_NM varchar(60) not null,
    CODE_DC varchar(200),
    USE_AT varchar(1) not null,
    FRST_REGIST_PNTTM timestamp not null,
    FRST_REGISTER_ID varchar(32) not null,
    LAST_UPDT_PNTTM timestamp,
    LAST_UPDUSR_ID varchar(32),
    primary key (CODE_ID, CODE)
);

merge into COMTCCMMNDETAILCODE target
using (values ('PENDING', '승인 대기'), ('APPROVED', '승인 완료')) incoming(code, name)
on target.CODE_ID = 'WORK_STATUS' and target.CODE = incoming.code
when not matched then insert (CODE_ID, CODE, CODE_NM, USE_AT, FRST_REGIST_PNTTM, FRST_REGISTER_ID)
values ('WORK_STATUS', incoming.code, incoming.name, 'Y', current_timestamp, 'system');
