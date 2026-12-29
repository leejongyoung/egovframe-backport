import unittest

from verification.transition.jdbc import imports as jdbc


NAME = 'org.egovframe.boot.security.EgovSecurityConfiguration'
ORDER = {'after': ('org.springframework.boot.jdbc.autoconfigure.DataSourceAutoConfiguration',),
         'before': ('org.springframework.boot.security.autoconfigure.SecurityAutoConfiguration',
                    'org.springframework.boot.security.autoconfigure.UserDetailsServiceAutoConfiguration',
                    'org.springframework.boot.security.autoconfigure.web.servlet.ServletWebSecurityAutoConfiguration')}
LISTING = '''  this_class: #8                          // org/egovframe/boot/security/EgovSecurityConfiguration
RuntimeVisibleAnnotations:
  0: #750(#751=[c#752],#753=[c#754])
    org.springframework.boot.autoconfigure.AutoConfiguration(
      before=[class Lorg/springframework/boot/security/autoconfigure/SecurityAutoConfiguration;,class Lorg/springframework/boot/security/autoconfigure/UserDetailsServiceAutoConfiguration;,class Lorg/springframework/boot/security/autoconfigure/web/servlet/ServletWebSecurityAutoConfiguration;]
      after=[class Lorg/springframework/boot/jdbc/autoconfigure/DataSourceAutoConfiguration;]
    )
  1: #755()
    org.springframework.security.config.annotation.web.configuration.EnableWebSecurity
BootstrapMethods:
'''


class JdbcTransitionTests(unittest.TestCase):
    def test_registration_cannot_be_commented_out_duplicated_or_shadowed(self):
        jdbc.registration(f'# reason\n  {NAME} # active\n', NAME)
        for text in (f'# {NAME}', NAME + 'Extra', f'{NAME}\n{NAME}', f'{NAME}\nother.Class'):
            with self.subTest(text=text), self.assertRaisesRegex(ValueError, '등록'):
                jdbc.registration(text, NAME)

    def test_class_annotation_direction_matters_but_member_order_does_not(self):
        jdbc.ordering(LISTING, NAME, ORDER)
        for listing in (LISTING.replace('after=', 'before='),
                        LISTING.replace('jdbc/autoconfigure', 'autoconfigure/jdbc'),
                        LISTING.replace(',class Lorg/springframework/boot/security/autoconfigure/'
                                        'UserDetailsServiceAutoConfiguration;', ''),
                        LISTING.replace('SecurityAutoConfiguration;', 'SecurityAutoConfigurationExtra;'),
                        LISTING.replace('RuntimeVisibleAnnotations:', '    RuntimeVisibleAnnotations:'),
                        LISTING.replace('RuntimeVisibleAnnotations:', 'RuntimeInvisibleAnnotations:'),
                        LISTING.replace('EgovSecurityConfiguration', 'OtherConfiguration')):
            with self.subTest(listing=listing), self.assertRaises(ValueError):
                jdbc.ordering(listing, NAME, ORDER)

    def test_old_descriptor_is_not_a_prefix_match(self):
        markers = jdbc.references(jdbc.JDBC)
        descriptor = b'Lorg/springframework/boot/autoconfigure/jdbc/DataSourceAutoConfiguration'
        self.assertTrue(any(marker in b'(' + descriptor + b';)V' for marker in markers))
        self.assertFalse(any(marker in descriptor + b'Extra;' for marker in markers))
