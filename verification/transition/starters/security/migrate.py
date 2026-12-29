"""고정 Beta-2의 시험 사본에서만 Boot 4·Security 7 API를 적용한다."""

from pathlib import Path
import re


# 두 관리자 모두 authorize가 이미 있으므로 6.5 전용 위임 메서드와 설명만 제거한다.
CHECK = re.compile(
    r'    /\*\*\n(?:     \*[^\n]*\n)+    @Deprecated\n    @Override\n'
    r'    public AuthorizationDecision check\(Supplier<Authentication> authentication, '
    r'RequestAuthorizationContext context\) \{\n        return [^;]+;\n    }\n\n'
)


def migrate(module: Path):
    root = module / 'src/main/java/org/egovframe/boot/security'
    changes = {}

    def transform(path, *edits):
        text = path.read_text(encoding='utf-8')
        for old, new in edits:
            if isinstance(old, re.Pattern):
                text, count = old.subn(new, text)
            else:
                count = text.count(old)
                text = text.replace(old, new)
            if count != 1:
                raise ValueError(f'{path.name}: 이행 대상이 한 곳이 아닙니다: {old}')
        changes[path] = text

    transform(module / 'pom.xml', ('  </dependencies>', '''    <dependency>
      <groupId>org.springframework.security</groupId>
      <artifactId>spring-security-access</artifactId>
    </dependency>
  </dependencies>'''))
    transform(root / 'EgovSecurityConfiguration.java',
              ('org.springframework.boot.autoconfigure.jdbc.DataSourceAutoConfiguration',
               'org.springframework.boot.jdbc.autoconfigure.DataSourceAutoConfiguration'),
              ('import org.springframework.boot.autoconfigure.security.servlet.SecurityAutoConfiguration;',
               'import org.springframework.boot.security.autoconfigure.SecurityAutoConfiguration;\n'
               'import org.springframework.boot.security.autoconfigure.UserDetailsServiceAutoConfiguration;\n'
               'import org.springframework.boot.security.autoconfigure.web.servlet.ServletWebSecurityAutoConfiguration;'),
              ('before = SecurityAutoConfiguration.class',
               'before = {SecurityAutoConfiguration.class, UserDetailsServiceAutoConfiguration.class, '
               'ServletWebSecurityAutoConfiguration.class}'),
              ('new EgovDaoAuthenticationProvider()', 'new EgovDaoAuthenticationProvider(jdbcUserService)'),
              ('new DaoAuthenticationProvider()', 'new DaoAuthenticationProvider(jdbcUserService)'),
              ('        provider.setUserDetailsService(jdbcUserService);\n', ''),
              ('RoleHierarchyImpl hierarchy = new RoleHierarchyImpl();\n'
               '        hierarchy.setHierarchy(hierarchyStrings.getIfAvailable());\n'
               '        return hierarchy;',
               'return RoleHierarchyImpl.fromHierarchy(hierarchyStrings.getIfAvailable());'))
    transform(root / 'EgovDaoAuthenticationProvider.java',
              ('import org.springframework.security.core.userdetails.UserDetails;',
               'import org.springframework.security.core.userdetails.UserDetails;\n'
               'import org.springframework.security.core.userdetails.UserDetailsService;'),
              ('    public void setIdSaltPasswordEncoder(',
               '    public EgovDaoAuthenticationProvider(UserDetailsService users) {\n'
               '        super(users);\n    }\n\n'
               '    public void setIdSaltPasswordEncoder('))
    for manager in ('EgovDatabaseAuthorizationManager', 'EgovMultipleRoleAuthorizationManager'):
        transform(root / f'{manager}.java', (CHECK, ''),
                  ('authorize(Supplier<Authentication>', 'authorize(Supplier<? extends Authentication>'))

    for path, text in changes.items():
        path.write_text(text, encoding='utf-8')
