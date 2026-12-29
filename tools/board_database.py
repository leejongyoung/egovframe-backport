"""검증용 WAR 복사본에서만 HSQL 설정과 드라이버를 임시 서버용으로 교체한다."""

import hashlib
import re
import shutil
from pathlib import Path
from zipfile import ZipFile

DATASOURCE = 'WEB-INF/classes/egovframework/spring/context-datasource.xml'
HSQL = 'WEB-INF/lib/hsqldb-2.7.4.jar'
# verification/database/pom.xml에 지정한 Maven Central의 두 JDBC 배포본.
DRIVERS = {
    'postgresql': ('org.postgresql.Driver', 'postgresql-42.7.15.jar',
                   '9776fca62dfc84f312d5c1aff9791f6f3cf56d518a8eca4a3a8dca7a95ef8881'),
    'mariadb': ('org.mariadb.jdbc.Driver', 'mariadb-java-client-3.5.11.jar',
                '42604178b9e57ec08ee0035079961516f086e455d0141f0b22c6eff29fb2fff4'),
}
NAMES = {'postgresql': 'PostgreSQL', 'mariadb': 'MariaDB'}
# URL·계정은 Tomcat에만 전달한다. 임시 WAR나 보고서에 접속 정보를 쓰지 않는다.
CONTEXT = b'''<beans xmlns="http://www.springframework.org/schema/beans"
    xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
    xsi:schemaLocation="http://www.springframework.org/schema/beans https://www.springframework.org/schema/beans/spring-beans.xsd">
  <bean id="dataSource" class="org.springframework.jdbc.datasource.DriverManagerDataSource">
    <property name="driverClassName" value="#{systemEnvironment['WEB_DB_DRIVER']}"/>
    <property name="url" value="#{systemEnvironment['WEB_DB_URL']}"/>
    <property name="username" value="#{systemEnvironment['WEB_DB_USER']}"/>
    <property name="password" value="#{systemEnvironment['WEB_DB_PASSWORD']}"/>
  </bean>
</beans>'''


def configure(deployed, engine, env):
    driver, name, expected = DRIVERS[engine]
    values = {key: env[key] for key in ('WEB_DB_URL', 'WEB_DB_USER', 'WEB_DB_PASSWORD', 'WEB_DB_DRIVER')}
    address = re.fullmatch(rf'jdbc:{engine}://127\.0\.0\.1:([1-9][0-9]{{0,4}})/[A-Za-z0-9_]+', values['WEB_DB_URL'])
    if (not address or int(address[1]) > 65535 or values['WEB_DB_DRIVER'] != driver
            or not values['WEB_DB_USER'] or not values['WEB_DB_PASSWORD']):
        raise ValueError('임시 DB 실행기의 루프백 주소와 시험 계정이 필요합니다.')
    jar = Path(env['WEB_DB_JAR']).read_bytes()
    if hashlib.sha256(jar).hexdigest() != expected:
        raise ValueError(f'{name} SHA-256 불일치')
    library = 'WEB-INF/lib/' + name
    pending = deployed.with_suffix('.tmp')
    # check_deployed가 대조한 원본은 중복 경로가 없고 HSQL과 원본 설정을 포함한다.
    with ZipFile(deployed) as source, ZipFile(pending, 'x') as target:
        if library in source.namelist():
            raise ValueError(f'기준 WAR에 이미 {name}이 있습니다.')
        for entry in source.infolist():
            if entry.filename == DATASOURCE:
                target.writestr(entry, CONTEXT)
            elif entry.filename == HSQL:
                entry.filename = library
                target.writestr(entry, jar)
            else:
                with source.open(entry) as src, target.open(entry, 'w') as dst:
                    shutil.copyfileobj(src, dst)
    pending.replace(deployed)
    return values
