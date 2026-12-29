package org.egovframe.backport;

import java.util.UUID;

import org.egovframe.boot.crypto.EgovCryptoProperties;
import org.egovframe.boot.crypto.EgovPasswordEncoder;
import org.egovframe.boot.crypto.service.EgovARIACryptoService;
import org.egovframe.boot.crypto.service.EgovDigestService;
import org.egovframe.boot.crypto.service.EgovEnvCryptoService;
import org.egovframe.boot.crypto.service.EgovGeneralCryptoService;
import org.junit.jupiter.api.Test;
import org.springframework.boot.autoconfigure.EnableAutoConfiguration;
import org.springframework.boot.test.context.runner.ApplicationContextRunner;
import org.springframework.context.annotation.Configuration;

import static org.assertj.core.api.Assertions.assertThat;

class CryptoStarterTest {
    @Configuration(proxyBeanMethods = false)
    @EnableAutoConfiguration
    static class Consumer {}

    private static ApplicationContextRunner consumer(boolean enabled) {
        String fixture = UUID.randomUUID().toString();
        EgovPasswordEncoder encoder = new EgovPasswordEncoder();
        encoder.setAlgorithm("SHA-256");
        return new ApplicationContextRunner().withUserConfiguration(Consumer.class)
                .withPropertyValues(
                        "org.egovframe.crypto.crypto=" + enabled,
                        "org.egovframe.crypto.algorithm=SHA-256",
                        "org.egovframe.crypto.algorithm-key=" + fixture,
                        "org.egovframe.crypto.algorithm-key-hash=" + encoder.encryptPassword(fixture),
                        "org.egovframe.crypto.crypto-block-size=2048",
                        "Globals.DbType=Trial");
    }

    @Test
    void discoversNamedServicesAndBindsProperties() {
        consumer(true).run(context -> {
            assertThat(context).hasNotFailed().hasSingleBean(EgovCryptoProperties.class)
                    .hasSingleBean(EgovEnvCryptoService.class);
            EgovCryptoProperties properties = context.getBean(EgovCryptoProperties.class);
            EgovEnvCryptoService service = context.getBean("egovEnvCryptoService", EgovEnvCryptoService.class);
            assertThat(properties.getCryptoBlockSize()).isEqualTo(2048);
            assertThat(service.getCryptoBlockSize()).isEqualTo(2048);
            assertThat(service.getCryptoAlgorithm()).isEqualTo("SHA-256");
            assertThat(service.getPasswordEncoder()).isSameAs(
                    context.getBean("egovEnvPasswordEncoderService", EgovPasswordEncoder.class));
            assertThat(service.getCryptoService()).isSameAs(
                    context.getBean("egovARIACryptoService", EgovARIACryptoService.class));
            assertThat(context.getBean(EgovGeneralCryptoService.class)).isSameAs(context.getBean("egovGeneralCryptoService"));
            assertThat(context.getBean(EgovDigestService.class)).isSameAs(context.getBean("egovDigestService"));
        });
    }

    @Test
    void enabledRoundTripsUtf8AndDecodesDatabaseField() {
        consumer(true).run(context -> {
            EgovEnvCryptoService service = context.getBean(EgovEnvCryptoService.class);
            assertThat(service.isCrypto()).isTrue();
            String text = "서울 + 부산 / 27%";
            String encoded = service.encrypt(text);
            assertThat(encoded).isNotBlank().isNotEqualTo(text);
            assertThat(service.decrypt(encoded)).isEqualTo(text);
            service.setUrl(encoded);
            assertThat(service.getUrl()).isEqualTo(text);
        });
    }

    @Test
    void disabledKeepsServiceAndReturnsDatabaseFieldUnchanged() {
        consumer(false).withPropertyValues("Globals.Trial.Url=jdbc:trial:서울").run(context -> {
            assertThat(context).hasNotFailed().hasSingleBean(EgovEnvCryptoService.class);
            EgovEnvCryptoService service = context.getBean(EgovEnvCryptoService.class);
            assertThat(context.getBean(EgovCryptoProperties.class).isCrypto()).isFalse();
            assertThat(service.isCrypto()).isFalse();
            assertThat(service.getUrl()).isEqualTo("jdbc:trial:서울");
            String encoded = service.encrypt("서울");
            assertThat(encoded).isNotBlank().isNotEqualTo("서울");
            service.setUrl(encoded);
            assertThat(service.getUrl()).isEqualTo(encoded);
        });
    }
}
