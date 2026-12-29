from http.client import HTTPResponse
import json
from pathlib import Path
import socket
from tempfile import TemporaryDirectory
from time import perf_counter_ns
import unittest

from verification.transition.portal import measure
from verification.transition.portal.persistent.flow import SEED


class PortalMeasureTests(unittest.TestCase):
    def exchange(self, rows, *, status=200, kind='application/json', extra=0):
        body = json.dumps(rows).encode()
        reader, writer = socket.socketpair()
        with reader, writer, HTTPResponse(reader) as response:
            reader.settimeout(1)
            writer.settimeout(1)
            writer.sendall((f'HTTP/1.1 {status} Response\r\nContent-Type: {kind}\r\n'
                            f'Content-Length: {len(body) + extra}\r\n\r\n').encode() + body)
            writer.shutdown(socket.SHUT_WR)
            response.begin()
            start = perf_counter_ns() - 1_000_000_000
            elapsed = measure.read_list(response, start)
            return elapsed, (perf_counter_ns() - start) / 1_000_000

    def test_full_json_response_includes_connection_wait_in_milliseconds(self):
        elapsed, upper = self.exchange(SEED, kind='application/json; charset=UTF-8')
        self.assertGreaterEqual(elapsed, 1000)
        self.assertLessEqual(elapsed, upper)

    def test_valid_json_cannot_mask_redirect_wrong_media_or_interrupted_transfer(self):
        for options in ({'status': 302}, {'kind': 'text/plain'}, {'extra': 10}):
            with self.subTest(options=options), self.assertRaises(ValueError):
                self.exchange(SEED, **options)

    def test_fast_but_wrong_list_cannot_be_counted(self):
        changes = [{'status': 'APPROVED'}, {'owner': 'approver'}, {'title': '변경'}, {'id': 3.0}]
        for change in changes:
            rows = [*SEED[:2], {**SEED[2], **change}, *SEED[3:]]
            with self.subTest(change=change), self.assertRaisesRegex(ValueError, '신청 목록'):
                self.exchange(rows)
        with self.assertRaisesRegex(ValueError, '순서'):
            self.exchange(list(reversed(SEED)))

    def test_existing_observation_is_never_replaced(self):
        with TemporaryDirectory() as folder:
            output = Path(folder) / 'measure.json'
            output.write_bytes(b'previous')
            with self.assertRaisesRegex(ValueError, '새 출력'):
                measure.compare(Path(folder), output)
            self.assertEqual(output.read_bytes(), b'previous')
