import hashlib
import tempfile
import unittest
from pathlib import Path

from tools.inventory import inventory


class InventoryTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.cache = Path(directory.name)
        self.coordinates = self.cache / "coordinates.csv"
        self.coordinates.write_text("group,artifact,version,tags\norg.example,example,1,v1\n", encoding="utf-8")
        self.pom = self.cache / "org/example/example/1/example-1.pom"
        self.pom.parent.mkdir(parents=True)

    def test_direct_metadata_only_with_inherited_coordinates(self):
        raw = b'''<project xmlns="http://maven.apache.org/POM/4.0.0">
          <parent><groupId>org.example</groupId><artifactId>parent</artifactId><version>1</version></parent>
          <artifactId>example</artifactId>
          <url>https://example.org/</url>
          <build><plugins><plugin><configuration>
            <licenses><license><name>Plugin only</name></license></licenses>
          </configuration></plugin></plugins></build>
        </project>'''.replace(b"\n", b"\r\n")
        self.pom.write_bytes(raw)
        row, = inventory(self.coordinates, self.cache)
        self.assertEqual(row[3], "found")
        self.assertEqual(row[5:], (hashlib.sha256(raw).hexdigest(), "", "", ""))

    def test_unusable_cache_is_not_evidence_of_remote_absence(self):
        for raw in (None, b"<project>", b"<html/>",
                    b"<project><groupId>org.example</groupId><artifactId>other</artifactId><version>1</version></project>"):
            with self.subTest(raw=raw):
                if raw is not None:
                    self.pom.write_bytes(raw)
                row, = inventory(self.coordinates, self.cache)
                self.assertEqual(row[3], "unknown")
                self.assertEqual(row[5:], ("", "", "", ""))
