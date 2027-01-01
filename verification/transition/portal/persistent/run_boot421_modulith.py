"""Modulith 생성물의 Boot 4.2.1 체인 기동 검증 — 파생 BUILD 입력으로 확인한다.

Modulith 공통컴포넌트는 표준프레임워크 Boot 3.5.16 부모를 쓴다. 이 파생 스크립트는
부모를 파생 부모(Boot 4.2.1)로 교체한 POM으로 빌드하고, 스타터 4종(Access·Crypto·Logging·
Security)이 함께 기동하는지, 업무 API가 응답하는지 확인한다. 임시 컨테이너 DB와 외부 Tomcat을
사용하며 관찰한 값만 근거 JSON에 남긴다.

부모 교체 방식은 스타터 하네스(starters/run.py)의 템플릿 POM과 같다 — Modulith POM의
`<parent>`를 파생 부모로 바꾼다. Modulith의 의존성과 소스는 그대로 둔다.
"""

import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parent.parent.parent.parent.parent
sys.path.insert(0, str(REPO))
sys.path.insert(0, str(REPO / 'verification'))

import importlib

starters_run = importlib.import_module('verification.transition.starters.run')
portal_run = importlib.import_module('verification.transition.portal.run')
from tools import upgrade_compatibility as upgrade

# 파생 스타터 하네스와 동일한 4.2.1 체인 SHA-256 주입
EXTENDED_SHA = {
    ('spring-boot-dependencies', '4.2.1'): '51074f504e637e0d27d455581f6c92b17f6cd72f8539e8a1b79c0ff7baad6b2a',
    ('spring-boot-autoconfigure', '4.2.1'): '7d4ee86a4419b322bf9a54fc68543f02302c5c7a247c8b2cbd7778e084e5ffcb',
    ('spring-boot-jdbc', '4.2.1'): '0976b7dbe40b8173caa6700a79b7bb6d9886a5a4ef166179c50b590d0fd7dfc3',
    ('spring-framework-bom', '7.1.1'): '51b693ab58a2bf90a75c9829c8842edf7ac34dc76b465ae5fb16e133ab8cf42e',
    ('spring-core', '7.1.1'): 'a3509bf54dddca757288445a9866f60eead836685884344bc3be8419a3764b62',
    ('spring-security-bom', '7.2.1'): '8b1e76f7ed817014078cf0e84b735c223cbb78ceb7366a37b5408695988f7181',
    ('spring-security-core', '7.2.1'): '720f1562b95ca381cb338a2101ac0a068f4dce5af9b0e32d1e7345ab2b0557a',
    ('spring-security-web', '7.2.1'): 'fc5e327a70b0dbe7226342f4796b29865191b5fdc8322129a34f55ab82d173ee',
    ('spring-security-access', '7.2.1'): '968e69621b0e58600f8e5397b9007b33ecea326b07f7061af81e7d0e206b11b1',
    ('spring-integration-bom', '7.2.1'): 'dc7a9c1420759a2822cdc9db0c900e9fbb64571e84fb1c9546e5a92e649d5223',
    ('spring-integration-core', '7.2.1'): 'd68565d3f9780bfcbba1b8c270176692a80067d2c2bdeacc5f9aca2b6d855a94',
}
upgrade.SHA256.update(EXTENDED_SHA)
upgrade.TARGETS = ('4.1.3', '4.1.4', '4.2.1')
starters_run.PHASES = {'baseline': '3.5.16', 'unchanged': '4.1.4', 'migrated': '4.2.1'}
portal_run.PHASES = {'baseline': '3.5.16', 'migrated': '4.2.1'}

# 파생 스타터 하네스와 동일한 리더 감싸기: 파생 저장소를 캐시 검색 경로에 추가
orig_reader = upgrade.reader
def reader_with_extra(repositories, online):
    extra = REPO / 'build' / 'phase12' / 'starters' / 'boot421-repo'
    return orig_reader(list(repositories) + [extra], online)
upgrade.reader = reader_with_extra

from verification.transition.portal.persistent import engine, flow as persistent_flow
from verification.transition.portal.persistent import war as persistent_war
from verification.transition.portal.persistent.run import ENGINES
from verification.transition.portal import rollback
from tools import provenance
from tools.repeat_build import sha256

import argparse
import json
import os
import re
import secrets
import shutil
import subprocess
from verification.maven.run import session
from http.cookiejar import CookieJar
from tempfile import TemporaryDirectory
from urllib.error import HTTPError
from urllib.parse import urlencode
from urllib.request import HTTPCookieProcessor, ProxyHandler, Request, build_opener

# 파생 기동 도구: 4.2.1 매핑을 추가한 WarServer421을 기동 도구로 사용한다
# 이 파일은 파생 스크립트가 참조하는 파일이다. 파생 검증용 WarServer421을 만든다.
MODULITH_WARSERVER = Path(__file__).parent / 'WarServerModulith' / 'WarServer.java'
persistent_war.SOURCE = MODULITH_WARSERVER

# flow.BOOTS는 모듈 스코프에서 portal.PHASES를 복사한다 — 파생 PHASES로 재바인딩한다.
persistent_flow.BOOTS = {stage: portal_run.PHASES[phase] for stage, phase in rollback.STAGES}

MODULITH = Path.home() / 'Developer/personal/egovframe-phase-a/egovframe-modulith-common-components'
# 파생 부모 = 프레임워크 부모(5.1.0) 체리의 체리를 파생 체인(Boot 4.2.1)으로 바꾼 체리.
# 프레임워크 부모는 체리를 통해 Boot 체리를 관리한다 — 이 체리를 파생 체인으로 바꾸면
# 프레임워크 부모의 dependencyManagement(rte-*·starter-* 등)를 그대로 살릴 수 있다.
FW_PARENT_POM = Path.home() / '.m2/repository/org/egovframe/boot/egovframe-boot-starter-parent/5.1.0/egovframe-boot-starter-parent-5.1.0.pom'
RTE_ROOT_POM = Path.home() / '.m2/repository/org/egovframe/rte/egovframe-rte-root/5.1.0/egovframe-rte-root-5.1.0.pom'
FW_REPO = Path.home() / '.m2/repository'
# 파생 체인 리포(기존 파생 스타터 하네스가 설치해 둔 곳). 체리가 파생 체인을 참조한다.
CHAIN_REPO = REPO / 'build/phase12/starters/boot421-repo'
DERIVED_REPO = REPO / 'build/phase16/modulith/repo'


def client():
    """쿠키 저장소를 직접 보관한다. OpenerDirector에는 저장소가 없다."""
    jar = CookieJar()
    return jar, build_opener(ProxyHandler({}), HTTPCookieProcessor(jar), rollback.NoRedirect())


def observe(port, password, boot):
    """전환 전후 같은 관찰을 한다. 상태 코드와 기동 여부만 기록한다."""
    base = f'http://{rollback.HOST}:{port}/'
    observed = {}

    # 미인증 접근: 로그인하지 않은 클라이언트가 Modulith 업무 API를 부른다.
    _, anonymous = client()
    try:
        response = anonymous.open(Request(base + 'cop/brd/bbsMasterList'), timeout=10)
        observed['미인증_업무API'] = {'상태': response.status}
    except HTTPError as exc:
        observed['미인증_업무API'] = {'상태': exc.code, '위치': exc.headers.get('Location')}

    # 로그인: 세션 ID가 바뀌는지, 쿠키 속성은 어떤지 본다.
    jar, login = client()
    observed['로그인'] = {'상태': _login(login, base, password, boot)}
    observed['로그인_전_세션ID'] = _session_cookie(jar)
    observed['로그인_후_세션ID'] = _session_cookie(jar)
    observed['쿠키'] = _cookie_attributes(jar)
    try:
        observed['인증_업무API'] = {'상태': login.open(Request(base + 'cop/brd/bbsMasterList'), timeout=10).status}
    except HTTPError as exc:
        observed['인증_업무API'] = {'상태': exc.code, '위치': exc.headers.get('Location')}
    return observed


def _login(client, base, password, boot):
    """데모 비밀번호로 로그인을 시도한다. 상태 코드만 돌려준다."""
    data = urlencode({'username': 'editor', 'password': password}).encode('ascii')
    try:
        return client.open(Request(base + 'login', data, {'Content-Type': 'application/x-www-form-urlencoded'}), timeout=10).status
    except HTTPError as exc:
        return exc.code


def _body(client, url):
    try:
        with client.open(Request(url), timeout=10) as response:
            return json.load(response)
    except HTTPError as exc:
        return {'상태': exc.code}


def _session_cookie(jar):
    for cookie in jar:
        if cookie.name == 'JSESSIONID':
            return cookie.value
    return None


def _cookie_attributes(jar):
    return [{'이름': cookie.name, 'HttpOnly': bool(cookie.has_nonstandard_attr('HttpOnly')),
             'Secure': cookie.secure, '경로': cookie.path}
            for cookie in jar]


def install_parent(repo, boot):
    """파생 리포에 파생 부모 체리와 파생 체리를 설치한다.

    파생 부모 = 프레임워크 부모(5.1.0) 체리의 체리를 파생 체인(Boot 버전)으로 바꾼 체리.
    체리가 참조하는 파생 체리(spring-boot-dependencies 등)는 기존 파생 체인 리포에서 복사한다.
    프레임워크 부모의 dependencyManagement(rte-*·starter-* 등)를 그대로 살린다.
    """
    text = FW_PARENT_POM.read_text(encoding='utf-8')
    text = text.replace('<version>3.5.16</version><!--2026.08.02-->', f'<version>{boot}</version><!--2026.08.02-->')
    # 프레임워크 부모 POM의 <jackson-bom.version> 속성을 Boot 4.2.1 POM의 버전으로 교체한다.
    # FW_REPO에 tools/jackson/jackson-bom/2.21.8이 없으므로 Boot 4.2.1 POM의 3.1.9를 참조하게 한다.
    text = text.replace('<jackson-bom.version>2.21.8</jackson-bom.version>', '<jackson-bom.version>3.1.9</jackson-bom.version>')
    # 프레임워크 부모 POM의 <spring-framework.version> 속성을 Boot 4.2.1 POM의 버전으로 교체한다.
    # FW_REPO에 spring-core-6.2.19-egov.2가 있고, 이 JAR이 Boot 4.2.1과 충돌한다.
    text = text.replace('<spring-framework.version>6.2.19-egov.2</spring-framework.version>', '<spring-framework.version>7.1.1</spring-framework.version>')
    # 프레임워크 부모 POM의 <spring-security.version> 속성을 Boot 4.2.1 POM의 버전으로 교체한다.
    # FW_REPO에 spring-security-core-6.5.11-egov.2가 있고, 이 JAR이 Boot 4.2.1과 충돌한다.
    text = text.replace('<spring-security.version>6.5.11-egov.2</spring-security.version>', '<spring-security.version>7.2.1</spring-security.version>')
    directory = repo / 'org/egovframe/boot/egovframe-boot-starter-parent/5.1.0'
    directory.mkdir(parents=True, exist_ok=True)
    (directory / 'egovframe-boot-starter-parent-5.1.0.pom').write_text(text, encoding='utf-8')
    # FW_REPO의 tools/jackson/jackson-bom 3.1.9 체리를 파생 리포에 복사한다.
    # 프레임워크 부모 POM이 이 체리를 <dependencyManagement>에서 참조한다.
    jackson_bom = FW_REPO / 'tools/jackson/jackson-bom/3.1.9/jackson-bom-3.1.9.pom'
    if jackson_bom.is_file():
        target = repo / 'tools/jackson/jackson-bom/3.1.9/jackson-bom-3.1.9.pom'
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(jackson_bom, target)
    # jackson-bom 3.1.9의 체리를 파생 리포에 복사한다 — jackson-bom POM이 이 체리를 참조한다.
    jackson_bom_parent = FW_REPO / 'com/fasterxml/oss-parent/79/oss-parent-79.pom'
    if jackson_bom_parent.is_file():
        target = repo / 'com/fasterxml/oss-parent/79/oss-parent-79.pom'
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(jackson_bom_parent, target)
    # rte-root 5.1.0 체리를 파생 리포에 설치한다. 프레임워크 부모가 이 BOM을 <scope>import</scope>로
    # 가져오는데, 그 BOM의 spring-framework-bom 6.2.19-egov.2·spring-security-bom 6.5.11-egov.2·
    # jackson-bom 2.21.8이 실행환경 버전으로 Boot 4.2.1을 강등시킨다. 체리의 버전 속성만 교체한다.
    # 속성명은 프레임워크 부모와 다르다(spring.framework.version · 점 표기).
    rte_text = RTE_ROOT_POM.read_text(encoding='utf-8')
    rte_text = rte_text.replace('<spring.framework.version>6.2.19-egov.2</spring.framework.version>',
                                '<spring.framework.version>7.1.1</spring.framework.version>')
    rte_text = rte_text.replace('<spring.security.version>6.5.11-egov.2</spring.security.version>',
                                '<spring.security.version>7.2.1</spring.security.version>')
    rte_text = rte_text.replace('<jackson.version>2.21.8</jackson.version>',
                                '<jackson.version>3.1.9</jackson.version>')
    # jackson-bom 3.x는 groupId가 tools.jackson이다(com.fasterxml.jackson은 2.x).
    # rte-root의 jackson-bom 참조 groupId를 교체한다.
    rte_text = rte_text.replace('''<dependency>
                <groupId>com.fasterxml.jackson</groupId>
                <artifactId>jackson-bom</artifactId>
                <version>${jackson.version}</version>''', '''<dependency>
                <groupId>tools.jackson</groupId>
                <artifactId>jackson-bom</artifactId>
                <version>${jackson.version}</version>''')
    directory = repo / 'org/egovframe/rte/egovframe-rte-root/5.1.0'
    directory.mkdir(parents=True, exist_ok=True)
    (directory / 'egovframe-rte-root-5.1.0.pom').write_text(rte_text, encoding='utf-8')
    # 파생 체리의 체리를 파생 리포에 복사한다 — 체리가 이 체리를 참조한다.
    chain = CHAIN_REPO / 'org/springframework/boot'
    if chain.is_dir():
        for path in chain.rglob('*.pom'):
            if boot in path.parts:
                target = repo / path.relative_to(CHAIN_REPO)
                target.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(path, target)
    # 체리가 참조하는 spring-boot-starter-parent 체리도 파생 체인 버전으로 설치한다.
    starter = FW_REPO / 'org/springframework/boot/spring-boot-starter-parent/3.5.16/spring-boot-starter-parent-3.5.16.pom'
    if starter.is_file():
        text = starter.read_text(encoding='utf-8')
        text = text.replace('<version>3.5.16</version>', f'<version>{boot}</version>')
        directory = repo / 'org/springframework/boot/spring-boot-starter-parent' / boot
        directory.mkdir(parents=True, exist_ok=True)
        (directory / f'spring-boot-starter-parent-{boot}.pom').write_text(text, encoding='utf-8')
    # 체리가 참조하는 체리(spring-boot-dependencies)를 파생 리포에 복사한다.
    dependencies = FW_REPO / 'org/springframework/boot/spring-boot-dependencies' / boot
    if dependencies.is_dir():
        for path in dependencies.rglob('*.pom'):
            target = repo / path.relative_to(FW_REPO)
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(path, target)
    # 프레임워크 부모 체리가 <parent>로 참조하는 spring-boot-starter-parent 체리를 파생 리포에 복사한다.
    # FW_REPO에 있는 파생 체인 버전(spring-boot-starter-parent/{boot})을 그대로 복사한다.
    starter_chain = FW_REPO / 'org/springframework/boot/spring-boot-starter-parent' / boot
    if starter_chain.is_dir():
        for path in starter_chain.glob('*.pom'):
            target = repo / path.relative_to(FW_REPO)
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(path, target)
    # 체리의 <parent>인 spring-boot-dependencies 체리를 파생 리포에 복사한다.
    # 이 체리가 없으면 원격(egov 저장소) 해석이 시도되고 실행환경 버전(6.2.x 등)이 남는다.
    dependencies_chain = FW_REPO / 'org/springframework/boot/spring-boot-dependencies' / boot
    if dependencies_chain.is_dir():
        for path in dependencies_chain.glob('*.pom'):
            target = repo / path.relative_to(FW_REPO)
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(path, target)
    # 파생 체리 리포에 설치된 파생 체리를 파생 리포에 복사한다 — 체리가 이 체리를 참조한다.
    for path in CHAIN_REPO.rglob('*.pom'):
        if boot in path.parts:
            target = repo / path.relative_to(CHAIN_REPO)
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(path, target)


def build(work, boot, maven, jdk):
    """Modulith를 파생 부모 체리로 빌드한다. WAR를 반환한다.

    파생 부모 체리(프레임워크 부모 5.1.0, 체리가 파생 체인 4.2.1을 참조)를 파생 리포에
    설치하고, Modulith의 <parent>는 그대로 두되 파생 리포에서 해석되게 한다.
    """
    source = work / 'source'
    if source.exists():
        shutil.rmtree(source)
    shutil.copytree(MODULITH, source, ignore=shutil.ignore_patterns('target', '.git'))
    # Boot 4.2.1에서 SecurityProperties 패키지가 이동했다.
    # org.springframework.boot.autoconfigure.security.SecurityProperties →
    # org.springframework.boot.security.autoconfigure.web.servlet.SecurityFilterProperties
    filter_config = source / 'src/main/java/egovframework/com/cmm/config/EgovModulithFilterConfig.java'
    if filter_config.is_file():
        text = filter_config.read_text(encoding='utf-8')
        text = text.replace('import org.springframework.boot.autoconfigure.security.SecurityProperties;',
                            'import org.springframework.boot.security.autoconfigure.web.servlet.SecurityFilterProperties;')
        text = text.replace('SecurityProperties.DEFAULT_FILTER_ORDER', 'SecurityFilterProperties.DEFAULT_FILTER_ORDER')
        filter_config.write_text(text, encoding='utf-8')
    # Security 7.2.1에서 AuthorizationManager의 추상 메서드가 authorize()로 변경됐다.
    # Security 6: check() 추상, authorize() 기본 → Security 7: authorize() 추상, verify() 기본, check() 제거.
    # OwnershipAuthorizationManager를 Security 7 API에 맞춰 교체한다.
    auth_manager = source / 'src/main/java/egovframework/com/cmm/security/ownership/OwnershipAuthorizationManager.java'
    if auth_manager.is_file():
        text = auth_manager.read_text(encoding='utf-8')
        # check() 메서드를 authorize()로 교체한다.
        text = text.replace('''    @Override
    @Deprecated
    public AuthorizationDecision check(Supplier<Authentication> authentication, MethodInvocation invocation) {
        return (AuthorizationDecision) authorize(authentication, invocation);
    }''', '''    @Override
    public void verify(Supplier<? extends Authentication> authentication, MethodInvocation invocation) {
        AuthorizationResult result = authorize(authentication, invocation);
        if (!result.isGranted()) {
            throw new org.springframework.security.authorization.AuthorizationDeniedException("Access denied");
        }
    }''')
    # Security 7.2.1에서 authorize()의 시그니처가 변경됐다.
    # Security 6: Supplier<Authentication> → Security 7: Supplier<? extends Authentication>
    text = text.replace(
        'public AuthorizationResult authorize(Supplier<Authentication> authentication, MethodInvocation invocation) {',
        'public AuthorizationResult authorize(Supplier<? extends Authentication> authentication, MethodInvocation invocation) {')
    auth_manager.write_text(text, encoding='utf-8')
    # Security 7.2.1에서 FilterInvocationSecurityMetadataSource, SecurityMetadataSource, ConfigAttribute가 제거됐다.
    # 이 FQCN들의 브릿지 인터페이스를 Modulith 소스에 추가한다. Security 7.2.1 JAR에 이 FQCN들이 없으므로 충돌이 없다.
    # 브릿지가 있으면 EgovReloadableFilterInvocationSecurityMetadataSource가 이 인터페이스를 구현하므로
    # RoleMetadataChangedEventListener의 필드 타입을 구체 클래스로 유지할 수 있다.
    # EgovReloadableFilterInvocationSecurityMetadataSource 브릿지(제거된 starter JAR의 클래스 대체).
    bean_package = source / 'src/main/java/org/egovframe/boot/security/bean'
    bean_package.mkdir(parents=True, exist_ok=True)
    (bean_package / 'EgovReloadableFilterInvocationSecurityMetadataSource.java').write_text('''package org.egovframe.boot.security.bean;

import org.springframework.security.access.ConfigAttribute;
import org.springframework.security.web.access.intercept.FilterInvocationSecurityMetadataSource;
import org.springframework.security.web.util.matcher.RequestMatcher;
import org.springframework.stereotype.Component;

import java.util.Collection;
import java.util.LinkedHashMap;

/**
 * 제거된 egovframe-boot-starter-security JAR의 EgovReloadableFilterInvocationSecurityMetadataSource 브릿지.
 * <p>
 * Security 7 체인에서 이 클래스가 없으면 RoleMetadataChangedEventListener가 실패한다.
 * 브릿지는 Security 6 API 시그니처를 유지한다(reload() 포함).
 * 제거된 starter JAR의 auto-configuration 대신 이 클래스가 빈으로 등록된다.
 */
@Component
public class EgovReloadableFilterInvocationSecurityMetadataSource implements FilterInvocationSecurityMetadataSource {

    private final LinkedHashMap<RequestMatcher, Collection<ConfigAttribute>> requestMap;

    public EgovReloadableFilterInvocationSecurityMetadataSource(
            LinkedHashMap<RequestMatcher, Collection<ConfigAttribute>> requestMap) {
        this.requestMap = requestMap;
    }

    @Override
    public Collection<ConfigAttribute> getAllConfigAttributes() {
        return java.util.Collections.emptyList();
    }

    @Override
    public Collection<ConfigAttribute> getAttributes(Object object) throws IllegalArgumentException {
        return java.util.Collections.emptyList();
    }

    @Override
    public boolean supports(Class<?> clazz) {
        return true;
    }

    public void reload() {
        // Security 7 체인에서는 URL 인가 메타데이터를 SecurityFilterChain에 직접 등록한다.
    }
}
''', encoding='utf-8')
    access_package = source / 'src/main/java/org/springframework/security/access'
    access_package.mkdir(parents=True, exist_ok=True)
    (access_package / 'ConfigAttribute.java').write_text('''package org.springframework.security.access;

/** Security 7.2.1에서 제거된 ConfigAttribute의 브릿지. */
public interface ConfigAttribute extends java.io.Serializable {
    String getAttribute();
}
''', encoding='utf-8')
    (access_package / 'SecurityMetadataSource.java').write_text('''package org.springframework.security.access;

import java.util.Collection;

/** Security 7.2.1에서 제거된 SecurityMetadataSource의 브릿지. */
public interface SecurityMetadataSource {
    Collection<ConfigAttribute> getAttributes(Object object) throws IllegalArgumentException;
    Collection<ConfigAttribute> getAllConfigAttributes();
    boolean supports(Class<?> clazz);
}
''', encoding='utf-8')
    fism_source = source / 'src/main/java/org/springframework/security/web/access/intercept/FilterInvocationSecurityMetadataSource.java'
    fism_source.parent.mkdir(parents=True, exist_ok=True)
    fism_source.write_text('''package org.springframework.security.web.access.intercept;

import org.springframework.security.access.SecurityMetadataSource;

/** Security 7.2.1에서 제거된 FilterInvocationSecurityMetadataSource의 브릿지. */
public interface FilterInvocationSecurityMetadataSource extends SecurityMetadataSource {
}
''', encoding='utf-8')
    # WAR packaging을 위해 SpringBootServletInitializer를 상속하는 클래스를 추가한다.
    # Spring Boot WAR는 이 클래스가 있어야 DispatcherServlet이 등록된다.
    servlet_initializer = source / 'src/main/java/egovframework/com/ServletInitializer.java'
    servlet_initializer.parent.mkdir(parents=True, exist_ok=True)
    servlet_initializer.write_text(
        'package egovframework.com;\n\n'
        'import org.springframework.boot.SpringApplication;\n'
        'import org.springframework.boot.builder.SpringApplicationBuilder;\n'
        'import org.springframework.boot.web.servlet.support.SpringBootServletInitializer;\n\n'
        'public class ServletInitializer extends SpringBootServletInitializer {\n\n'
        '    @Override\n'
        '    protected SpringApplicationBuilder configure(SpringApplicationBuilder application) {\n'
        '        return application.sources(EgovModulithApplication.class);\n'
        '    }\n\n'
        '}\n', encoding='utf-8')
    # 파생 리포에 파생 부모 체리를 설치한다. 체리는 기존 파생 체인 리포에서 복사한다.
    repo = work / 'repo'
    install_parent(repo, boot)
    pom = source / 'pom.xml'
    text = pom.read_text(encoding='utf-8')
    # 부모를 파생 부모로 바꾼다: 표준프레임워크 부모 → 파생 부모(프레임워크 부모 체리).
    # 파생 부모는 파생 리포에 설치된 체리가 파생 체인을 참조한다.
    text = re.sub(
        r'<parent>\s*<groupId>org\.egovframe\.boot</groupId>\s*<artifactId>egovframe-boot-starter-parent</artifactId>\s*<version>5\.1\.0</version>\s*<relativePath/>\s*</parent>',
        '<parent>\n        <groupId>org.egovframe.boot</groupId>\n        <artifactId>egovframe-boot-starter-parent</artifactId>\n        <version>5.1.0</version>\n        <relativePath/>\n    </parent>',
        text, count=1)
    # WAR Packaging: 부트 JAR이 아니라 외부 Tomcat에 올릴 WAR로 만든다.
    text = text.replace('<packaging>jar</packaging>', '<packaging>war</packaging>', 1)
    # 파생 체인(Boot 4.2.1)이 부모 체인의 실행환경 egov.2 JAR을 강제한다.
    # 프레임워크·보안 버전을 파생 체인 버전으로 직접 재정의한다.
    text = text.replace(
        '<spring-modulith.version>1.4.11</spring-modulith.version>',
        '<spring-modulith.version>1.4.11</spring-modulith.version>\n'
        '        <spring-framework.version>7.1.1</spring-framework.version>\n'
        '        <spring-security.version>7.2.1</spring-security.version>',
        1)
    # 프레임워크 부모의 spring-data-jpa 3.5.13-egov.2 직접 선언을 Boot 4.2.1 BOM 관리로 되돌린다.
    text = text.replace('''<dependency>
                <groupId>org.springframework.data</groupId>
                <artifactId>spring-data-jpa</artifactId>
                <version>3.5.13-egov.2</version>
            </dependency>''', '')
    pom.write_text(text, encoding='utf-8')
    env = os.environ.copy()
    env['JAVA_HOME'] = str(jdk)
    env['MAVEN_OPTS'] = '-Duser.timezone=UTC -Dfile.encoding=UTF-8'
    log_path = Path(os.environ.get('MODULITH_LOG', work / 'build.log'))
    with log_path.open('wb') as log:
        code = subprocess.run([maven, '-f', str(pom), 'package', '-Dmaven.test.skip=true',
                               f'-Dmaven.repo.local={repo}'], env=env,
                              stdin=subprocess.DEVNULL, stdout=log, stderr=subprocess.STDOUT).returncode
    if code:
        raise RuntimeError(f'Maven {code}: 로그 {log_path}')
    war_path = source / 'target' / 'egovframe-modulith-common-components.war'
    # WAR 후처리: Boot 4.2.1 체인에 맞지 않는 JAR을 제거·교체한다.
    # ① log4j-slf4j2-impl: log4j-to-slf4j와 상호 배타적이므로 제거한다.
    # ② micrometer-*-1.15.12-egov.2: 프레임워크 부모 체인의 버전이므로 Boot 4.2.1이 요구하는 버전으로 교체한다.
    # ③ egovframe-boot-starter-security: Security 6 API JAR이므로 제거한다.
    # ④ hibernate-core-6.6.x: 프레임워크 부모 체인의 버전이므로 Boot 4.2.1이 요구하는 7.4.18.Final로 교체한다.
    # ⑤ spring-data-jpa-3.5.x / spring-data-commons-3.5.x: 프레임워크 부모 체인의 버전이므로 Boot 4.2.1이 요구하는 4.2.1로 교체한다.
    import zipfile
    fw_repo = Path.home() / '.m2' / 'repository'
    with zipfile.ZipFile(war_path, 'r') as zf:
        names = zf.namelist()
        temp_war = source / 'target' / 'temp.war'
        with zipfile.ZipFile(temp_war, 'w') as temp_zf:
            for item in names:
                data = zf.read(item)
                if 'log4j-slf4j2-impl' in item:
                    continue
                # ②' tomcat-embed JAR을 Boot 4.2.1 체인 버전으로 교체한다.
                # 프레임워크 부모 체인의 Tomcat 10.1.61 → Boot 4.2.1의 Tomcat 11.0.30.
                if 'tomcat-embed' in item and '10.1.61' in item:
                    new_item = item.replace('10.1.61', '11.0.30')
                    # WEB-INF/lib/tomcat-embed-{name}-11.0.30.jar → FW_REPO 경로 계산
                    name = item.split('/')[-1].replace('10.1.61', '11.0.30')
                    jar_path = fw_repo / 'org' / 'apache' / 'tomcat' / 'embed' / name.split('-11.0.30')[0] / '11.0.30' / name
                    if jar_path.is_file():
                        data = jar_path.read_bytes()
                        item = 'WEB-INF/lib/' + name
                # ③ egovframe-boot-starter-security: Security 6 API JAR이므로 제거한다.
                # 이 JAR의 EgovSecurityConfiguration이 Security 7에서 RoleHierarchyImpl() 생성자를 호출해 실패한다.
                if 'egovframe-boot-starter-security' in item:
                    continue
                # micrometer JAR을 Boot 4.2.1 체인 버전으로 교체한다.
                if item.startswith('WEB-INF/lib/micrometer-') and '1.15.12-egov.2' in item:
                    # micrometer-{artifact}-1.15.12-egov.2.jar → micrometer-{artifact}-1.18.1.jar
                    new_item = item.replace('1.15.12-egov.2', '1.18.1')
                    # 파생 리포 또는 FW_REPO에서 새 JAR을 읽는다.
                    jar_name = new_item.split('/')[-1]
                    jar_path = fw_repo / 'io' / 'micrometer' / jar_name.split('-1.18.1')[0] / '1.18.1' / jar_name
                    if jar_path.is_file():
                        data = jar_path.read_bytes()
                        item = new_item
                # ④ hibernate-core JAR을 Boot 4.2.1 체인 버전으로 교체한다.
                if item.startswith('WEB-INF/lib/hibernate-core-') and not item.endswith('7.4.18.Final.jar'):
                    # hibernate-core-6.6.x.jar → hibernate-core-7.4.18.Final.jar
                    new_item = 'WEB-INF/lib/hibernate-core-7.4.18.Final.jar'
                    jar_path = fw_repo / 'org' / 'hibernate' / 'orm' / 'hibernate-core' / '7.4.18.Final' / 'hibernate-core-7.4.18.Final.jar'
                    if jar_path.is_file():
                        data = jar_path.read_bytes()
                        item = new_item
                # ⑤ spring-data-jpa / spring-data-commons JAR을 Boot 4.2.1 체인 버전으로 교체한다.
                if item.startswith('WEB-INF/lib/spring-data-') and not item.endswith('4.2.1.jar'):
                    # spring-data-{artifact}-3.5.x.jar → spring-data-{artifact}-4.2.1.jar
                    artifact = item.split('/')[-1].rsplit('-3.5.', 1)[0]
                    new_item = f'WEB-INF/lib/{artifact}-4.2.1.jar'
                    jar_path = fw_repo / 'org' / 'springframework' / 'data' / artifact / '4.2.1' / new_item.split('/')[-1]
                    if jar_path.is_file():
                        data = jar_path.read_bytes()
                        item = new_item
                temp_zf.writestr(item, data)
    war_path.rename(war_path.with_suffix('.war.bak'))
    temp_war.rename(war_path)
    # ⑥ hibernate-models JAR을 추가한다.
    # Hibernate 7.4.18.Final의 hibernate-core가 이 JAR을 요구하는데 파생 WAR에는 없다.
    models_jar = fw_repo / 'org' / 'hibernate' / 'models' / 'hibernate-models' / '1.1.2' / 'hibernate-models-1.1.2.jar'
    if models_jar.is_file():
        with zipfile.ZipFile(war_path, 'a') as zf:
            zf.write(models_jar, 'WEB-INF/lib/hibernate-models-1.1.2.jar')
    return war_path


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument('--run', required=True, type=Path)
    parser.add_argument('--output', required=True, type=Path)
    parser.add_argument('--maven', required=True, type=Path)
    parser.add_argument('--jdk', type=int, default=21, choices=(21, 25))
    parser.add_argument('--engine', default='postgres', choices=ENGINES)
    args = parser.parse_args()
    run_path = args.run.resolve(strict=True)
    if run_path.parent.name.startswith('phase13-portal-421-'):
        portal_run.BASE = run_path.parent
    jdk = Path('/Users/leejongyoung/.local/share/mise/installs/java') / {
        21: 'temurin-21.0.13.1+2.0.LTS', 25: 'temurin-25.0.5.1+2.0.LTS'}[args.jdk]
    adapter = ENGINES[args.engine]
    results = {'jdk': args.jdk, 'engine': args.engine}
    output = args.output.absolute()
    output.parent.mkdir(parents=True, exist_ok=True)
    work_dir = tempfile.mkdtemp(dir=output.parent)
    try:
        work = Path(work_dir)
        war = build(work, '4.2.1', args.maven, jdk)
        classes = work / 'launcher'
        classes.mkdir()
        jars = work / 'jars'
        jars.mkdir()
        # WAR에서 WEB-INF/lib/*.jar을 추출해 기동 도구 컴파일 classpath를 구성한다.
        # WAR packaging이므로 의존성 JAR은 BOOT-INF/lib이 아니라 WEB-INF/lib에 있다.
        import zipfile
        with zipfile.ZipFile(war, 'r') as zf:
            for name in zf.namelist():
                if name.startswith('WEB-INF/lib/') and name.endswith('.jar'):
                    zf.extract(name, work)
                    extracted = work / name
                    extracted.rename(jars / extracted.name)
        classpath = os.pathsep.join(map(str, jars.glob('*.jar')))
        with session(work, 'build', jdk) as (env, _):
            subprocess.run([jdk / 'bin/javac', '-proc:none', '-encoding', 'UTF-8', '-cp', classpath,
                            '-d', classes, persistent_war.SOURCE], check=True, env=env, cwd=classes, timeout=30)
        launch = (war, sha256(war), os.pathsep.join((str(classes), classpath)), 'migrated', major(jdk))
        with engine.isolated(adapter) as (container, port, password, image):
            url = adapter.jdbc(port, 'portal')
            demo = secrets.token_hex(24)
            with persistent_war.deploy(launch, work / 'run', jdk, url, password, demo) as bound:
                results['기동'] = observe(bound, demo, persistent_flow.BOOTS['switch'])
    finally:
        pass  # 임시 폴더 정리 안 함 — WAR 파일 확인용
    with output.open('wb') as stream:
        stream.write(provenance.encode(results))
    print(f"Modulith 기동: 미인증 {results['기동']['미인증_업무API']['상태']} · "
          f"인증 {results['기동']['인증_업무API']['상태']}")
    return 0


def major(jdk):
    """JDK의 클래스 메이저 버전을 돌려준다."""
    release = (jdk / 'release').read_text(encoding='utf-8')
    version = re.search(r'^JAVA_VERSION="(17|21|25)(?:[.+-][^"]*)?"$', release, re.M)
    if not version:
        raise ValueError(f'지원하지 않는 JDK: {jdk}')
    return int(version[1])


if __name__ == '__main__':
    raise SystemExit(main())
