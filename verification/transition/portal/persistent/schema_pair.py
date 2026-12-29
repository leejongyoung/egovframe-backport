"""포털 DB에서 스키마 버전과 업무 테이블·열을 읽어 전환 전후를 비교한다."""

from . import backup, postgres

TABLES = ('work_request', 'work_attachment', 'work_audit', 'work_summary')


def _sql(adapter):
    if adapter is postgres:
        columns = ("SELECT c.relname, string_agg(a.attname, ',' ORDER BY a.attnum) FROM pg_class c "
                   'JOIN pg_attribute a ON a.attrelid = c.oid WHERE c.relnamespace = \'public\'::regnamespace '
                   "AND c.relkind = 'r' AND a.attnum > 0 AND NOT a.attisdropped GROUP BY c.relname;")
    else:
        columns = (f"SELECT table_name, GROUP_CONCAT(column_name ORDER BY ordinal_position) "
                   'FROM information_schema.columns '
                   "WHERE table_schema = database() AND table_name IN ({names}) GROUP BY table_name;").format(
                       names=', '.join("'" + name + "'" for name in TABLES))
    return "SELECT version FROM portal_schema;\n" + columns


def snapshot(adapter, container, password):
    rows = backup._readback(adapter, container, password, 'portal').state
    version = next((line.partition('\t')[2] for line in rows.splitlines() if line.startswith('schema\t')), None)
    if version != '2':
        raise ValueError('포털 DB의 스키마 버전이 2가 아닙니다.')
    return version


def compare(before, after):
    if before != after:
        raise ValueError('전환 전후 포털 스키마 버전 불일치')
