"""GitHub 호스팅 Windows에서 원본 시험 JVM의 IPv4·IPv6 소켓을 차단한다."""

import os
import re
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory


# Windows SDK의 구조체·GUID를 직접 쓴다. 방화벽 프로필이나 영구 정책은 바꾸지 않는다.
_GUARD = r'''
#include <windows.h>
#include <initguid.h>
#include <fwpmu.h>
#include <cstdio>
#include <cstdlib>

void check(DWORD error, const char* stage) {
    if (error) {
        fprintf(stderr, "%s: 0x%08lx\n", stage, error);
        exit(125);
    }
}

void block(HANDLE engine, GUID sublayer, const wchar_t* path) {
    FWP_BYTE_BLOB* app = nullptr;
    check(FwpmGetAppIdFromFileName0(path, &app), "FwpmGetAppIdFromFileName");
    FWPM_FILTER_CONDITION0 condition{};
    condition.fieldKey = FWPM_CONDITION_ALE_APP_ID;
    condition.matchType = FWP_MATCH_EQUAL;
    condition.conditionValue.type = FWP_BYTE_BLOB_TYPE;
    condition.conditionValue.byteBlob = app;
    GUID layers[] = {FWPM_LAYER_ALE_RESOURCE_ASSIGNMENT_V4, FWPM_LAYER_ALE_RESOURCE_ASSIGNMENT_V6,
                     FWPM_LAYER_ALE_AUTH_CONNECT_V4, FWPM_LAYER_ALE_AUTH_CONNECT_V6};
    for (auto layer : layers) {
        FWPM_FILTER0 filter{};
        wchar_t name[] = L"Offline reactor JVM";
        filter.displayData.name = name;
        filter.layerKey = layer;
        filter.subLayerKey = sublayer;
        filter.action.type = FWP_ACTION_BLOCK;
        filter.numFilterConditions = 1;
        filter.filterCondition = &condition;
        check(FwpmFilterAdd0(engine, &filter, nullptr, nullptr), "FwpmFilterAdd");
    }
    FwpmFreeMemory0(reinterpret_cast<void**>(&app));
}

DWORD launch(HANDLE job, wchar_t* command) {
    STARTUPINFOW startup{};
    startup.cb = sizeof(startup);
    startup.dwFlags = STARTF_USESTDHANDLES;
    startup.hStdInput = GetStdHandle(STD_INPUT_HANDLE);
    startup.hStdOutput = startup.hStdError = GetStdHandle(STD_OUTPUT_HANDLE);
    PROCESS_INFORMATION process{};
    if (!CreateProcessW(nullptr, command, nullptr, nullptr, TRUE, CREATE_SUSPENDED,
                        nullptr, nullptr, &startup, &process)) check(GetLastError(), "CreateProcess");
    if (!AssignProcessToJobObject(job, process.hProcess)) {
        DWORD error = GetLastError();
        TerminateProcess(process.hProcess, 125);
        check(error, "AssignProcessToJobObject");
    }
    if (ResumeThread(process.hThread) == DWORD(-1)) check(GetLastError(), "ResumeThread");
    CloseHandle(process.hThread);
    if (WaitForSingleObject(process.hProcess, INFINITE) != WAIT_OBJECT_0) check(GetLastError(), "Wait");
    DWORD result;
    if (!GetExitCodeProcess(process.hProcess, &result)) check(GetLastError(), "GetExitCodeProcess");
    CloseHandle(process.hProcess);
    return result;
}

int wmain(int argc, wchar_t** argv) {
    if (argc < 4) return 125;
    HANDLE engine;
    FWPM_SESSION0 session{};
    session.flags = FWPM_SESSION_FLAG_DYNAMIC;
    check(FwpmEngineOpen0(nullptr, RPC_C_AUTHN_WINNT, nullptr, &session, &engine), "FwpmEngineOpen");
    FWPM_SUBLAYER0 sublayer{};
    check(CoCreateGuid(&sublayer.subLayerKey), "CoCreateGuid");
    wchar_t name[] = L"Original runtime tests";
    sublayer.displayData.name = name;
    sublayer.weight = 0xffff;
    check(FwpmSubLayerAdd0(engine, &sublayer, nullptr), "FwpmSubLayerAdd");
    for (int i = 3; i < argc; ++i) block(engine, sublayer.subLayerKey, argv[i]);

    HANDLE job = CreateJobObjectW(nullptr, nullptr);
    if (!job) check(GetLastError(), "CreateJobObject");
    JOBOBJECT_EXTENDED_LIMIT_INFORMATION limits{};
    limits.BasicLimitInformation.LimitFlags = JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE;
    if (!SetInformationJobObject(job, JobObjectExtendedLimitInformation, &limits, sizeof(limits)))
        check(GetLastError(), "SetInformationJobObject");
    check(launch(job, argv[1]), "JVM isolation probe");
    DWORD status = launch(job, argv[2]);
    if (!CloseHandle(job)) check(GetLastError(), "CloseHandle(job)");
    check(FwpmEngineClose0(engine), "FwpmEngineClose");
    fprintf(stderr, "Windows: dynamic WFP IPv4/IPv6, JVM bind denied, job and session closed\n");
    return status;
}
'''

# 테스트 대상에 접속하거나 listen하지 않고 같은 세션에서 JVM의 바인드 거부를 확인한다.
_PROBE = r'''
import java.net.*;
import java.util.List;

public class OfflineProbe {
    public static void main(String[] args) throws Exception {
        String version = System.getProperty("java.specification.version");
        if (version.equals("1.8")) {
            // JDK 8 silently falls back to the Windows resolver if the provider is missing.
            java.lang.reflect.Field field = InetAddress.class.getDeclaredField("nameServices");
            field.setAccessible(true);
            List<?> services = (List<?>) field.get(null);
            if (services.size() != 1 || !services.get(0).getClass().getName().equals(
                    "sun.net.spi.nameservice.dns.DNSNameService")) throw new IllegalStateException();
        } else if (!version.equals("17") || System.getProperty("jdk.net.hosts.file") == null) {
            throw new IllegalStateException();
        }
        try (Socket socket = new Socket()) {
            try {
                socket.bind(new InetSocketAddress(InetAddress.getLoopbackAddress(), 0));
            } catch (SocketException denied) {
                return;
            }
            throw new IllegalStateException("Unexpected JVM bind");
        }
    }
}
'''

_READY = b'Windows: dynamic WFP IPv4/IPv6, JVM bind denied, job and session closed'


def _build_guard(work: Path, cmd: Path, jdk: Path, env: dict[str, str]) -> None:
    vswhere = Path(os.environ['ProgramFiles(x86)']) / 'Microsoft Visual Studio/Installer/vswhere.exe'
    install = subprocess.check_output([vswhere, '-latest', '-products', '*', '-requires',
                                       'Microsoft.VisualStudio.Component.VC.Tools.x86.x64',
                                       '-property', 'installationPath', '-utf8'], encoding='utf-8').strip()
    if not install:
        raise ValueError('Windows SDK와 Visual C++ x64 도구가 필요합니다.')
    setup = Path(install) / 'VC/Auxiliary/Build/vcvars64.bat'
    (work / 'guard.cpp').write_text(_GUARD, encoding='ascii')
    (work / 'OfflineProbe.java').write_text(_PROBE, encoding='ascii')
    subprocess.run(f'"{cmd}" /d /s /c "call "{setup}" >nul && cl /nologo guard.cpp fwpuclnt.lib ole32.lib"',
                   cwd=work, check=True)
    subprocess.run([jdk / 'bin/javac.exe', '-proc:none', 'OfflineProbe.java'], cwd=work, env=env, check=True,
                   stdout=subprocess.DEVNULL, stderr=subprocess.STDOUT)


def _maven(cmd: Path, command: list[str]) -> str:
    # mvn.cmd가 %*를 다시 확장한다. 공백은 인용하고 셸 확장·리디렉션 문자는 받지 않는다.
    if any(re.search(r'[\x00-\x1f"%!?&|<>^]', arg) for arg in command):
        raise ValueError('Windows 배치 파일에서 안전하게 전달할 수 없는 인수입니다.')
    return f'"{cmd}" /d /v:off /s /c "{subprocess.list2cmdline(command)}"'


def run(command: list[str], cwd: Path, env: dict[str, str], log: Path) -> int:
    if (sys.platform != 'win32' or os.environ.get('RUNNER_ENVIRONMENT') != 'github-hosted'
            or env.get('GITHUB_ACTIONS') != 'true' or env.get('RUNNER_OS') != 'Windows'
            or sys.getwindowsversion().build < 26100):
        raise ValueError('GitHub 호스팅 windows-2025 러너 전용입니다.')
    if env.get('RUNNER_TEMP') != os.environ['RUNNER_TEMP']:
        raise ValueError('러너 임시 경로가 일치하지 않습니다.')
    # 긴 모듈 경로 때문에 공통 워크플로가 임시 드라이브 루트에 만든 전용 폴더다.
    base = Path(os.environ['BASE']).resolve(strict=True)
    if base.parent != Path(Path(env['RUNNER_TEMP']).anchor) or not base.name.startswith('rt-'):
        raise ValueError('Windows 전용 작업 폴더가 필요합니다.')
    mvn = Path(command[0])
    repo = [arg.split('=', 1)[1] for arg in command if arg.startswith('-Dmaven.repo.local=')]
    if len(repo) != 1:
        raise ValueError('전용 Maven 저장소 하나를 지정하세요.')
    for path in (cwd, mvn, Path(env['HOME']), Path(env['TMPDIR']), Path(repo[0]), log.parent):
        if not path.is_absolute() or base not in path.resolve(strict=True).parents:
            raise ValueError('원본·Maven·홈·캐시·임시 폴더·로그는 전용 작업 폴더 아래에 두세요.')
    if mvn.name.lower() != 'mvn.cmd' or '-o' not in command:
        raise ValueError('오프라인 Maven 명령이 필요합니다.')

    system = Path(os.environ['SystemRoot'])
    cmd = system / 'System32/cmd.exe'
    batch = _maven(cmd, command)
    jdk = Path(env['JAVA_HOME']).resolve(strict=True)
    java = (jdk / 'bin/java.exe').resolve(strict=True)
    apps = [java, jdk / 'bin/javac.exe']
    for name in ('bin/javaw.exe', 'jre/bin/java.exe', 'jre/bin/javaw.exe'):
        if (jdk / name).is_file():
            apps.append((jdk / name).resolve(strict=True))
    child = {key: env[key] for key in ('HOME', 'TMPDIR', 'JAVA_TOOL_OPTIONS', 'MAVEN_OPTS', 'TZ', 'LANG',
                                       'LC_ALL', 'MAVEN_CONFIG') if key in env}
    child.update(SYSTEMROOT=str(system), WINDIR=str(system), COMSPEC=str(cmd), PATHEXT='.COM;.EXE;.BAT;.CMD',
                 PATH=f'{jdk}\\bin;{system}\\System32;{system}', JAVA_HOME=str(jdk), USERPROFILE=env['HOME'],
                 TEMP=env['TMPDIR'], TMP=env['TMPDIR'], MAVEN_SKIP_RC='1', MAVEN_BASEDIR=str(cwd))
    with TemporaryDirectory(dir=env['TMPDIR']) as folder:
        work = Path(folder)
        _build_guard(work, cmd, jdk, child)
        hosts = work / 'hosts'
        hosts.write_text('127.0.0.1 localhost\n::1 localhost\n', encoding='ascii')
        child['JAVA_TOOL_OPTIONS'] += (f' "-Djdk.net.hosts.file={hosts}" -Dsun.net.spi.nameservice.provider.1=dns,sun'
                                       ' -Dsun.net.spi.nameservice.nameservers=127.0.0.1')
        probe = subprocess.list2cmdline([java, '-cp', work, 'OfflineProbe'])
        with log.open('xb') as stream:
            result = subprocess.run([work / 'guard.exe', probe, batch, *apps], cwd=cwd, env=child,
                                    stdin=subprocess.DEVNULL, stdout=stream, stderr=subprocess.PIPE)
        if result.stderr.strip() != _READY:
            raise ValueError(f'Windows 시험 격리 실패 ({result.returncode}): {result.stderr.decode("ascii").strip()}')
    print(_READY.decode('ascii'), flush=True)
    return result.returncode
