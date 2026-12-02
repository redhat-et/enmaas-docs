import importlib.util
from pathlib import Path
import tempfile
import unittest

spec = importlib.util.spec_from_file_location('check_docs', Path(__file__).resolve().parents[1] / 'scripts/check_docs.py')
c = importlib.util.module_from_spec(spec)
spec.loader.exec_module(c)


class ContentChecks(unittest.TestCase):
    def test_rejects_private_deployment_hosts_and_internal_links(self):
        for text in ['https://service.corp.invalid/v1', 'https://git.example.net/team/repo',
                     'https://cluster.example.org', 'ssh admin@192.0.2.10']:
            with self.subTest(text=text):
                self.assertTrue(c.check_text(text, 'fixture.md'))

    def test_allows_examples_loopback_and_public_sources(self):
        text = 'https://api.example.com/v1 http://127.0.0.1:8080 https://github.com/redhat-et/enmaas-helm'
        self.assertEqual(c.check_text(text, 'fixture.md'), [])

    def test_allows_only_documented_private_ip_placeholder(self):
        self.assertEqual(c.check_text('http://10.0.0.4:8000 10.0.0.4/32', 'fixture.md'), [])
        for address in ['10.0.0.5', '172.31.19.99', '192.168.1.1']:
            with self.subTest(address=address):
                self.assertTrue(c.check_text('http://' + address + ':8000', 'fixture.md'))

    def test_rejects_credential_shaped_content(self):
        self.assertTrue(c.check_text('api_key = "sk-' + 'a' * 32 + '"', 'fixture.toml'))

    def test_checks_json_toml_and_curl_payloads(self):
        good = '```json\n{"model":"example"}\n```\n```toml\nbase_url="https://api.example.com/v1"\n```\n```bash\ncurl https://api.example.com/v1/responses -d \'{"input":"hello"}\'\n```\n'
        self.assertEqual(c.check_text(good, 'fixture.md'), [])
        for bad in ['```json\n{"broken":}\n```', '```toml\nbase_url = [\n```',
                    '```bash\ncurl https://api.example.com -d \'{"broken":}\'\n```']:
            self.assertTrue(c.check_text(bad, 'fixture.md'))

    def test_checks_downloadable_configuration_files(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'fixture.json'
            path.write_text('{"model":}')
            self.assertTrue(c.check_file(path))
            path.write_text('{"model":"example"}')
            self.assertEqual(c.check_file(path), [])


if __name__ == '__main__':
    unittest.main()
