"""Unit tests for tools/ps4/p93/agent33/audit_owner_final_declaration_agent33.py.

Builds a synthetic owner-delivery tree in a temp dir, patches the tool's expected
file hashes to the synthetic files, checks PASS, then mutates pins and checks FAIL.
"""
import hashlib
import importlib.util
import json
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
TOOL = ROOT / "tools" / "ps4" / "p93" / "agent33" / "audit_owner_final_declaration_agent33.py"
spec = importlib.util.spec_from_file_location("agent33_owner_decl", TOOL)
m = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


class TestOwnerFinalDeclarationAudit(unittest.TestCase):
    def _build(self, tmp: Path):
        ev = tmp / "reports" / "evidence" / "p93"
        md = ev / "release_metadata"
        md.mkdir(parents=True)
        (tmp / "reports" / "tasks").mkdir(parents=True)
        report = b'{"result": "ok"}\n'
        (md / "package-report.json").write_bytes(report)
        bi_lines = [
            "elf_sha256=" + m.ELF_SHA, "elf_bytes=" + str(m.ELF_BYTES),
            "eboot_sha256=" + m.EBOOT_SHA, "eboot_bytes=" + str(m.EBOOT_BYTES),
            "oelf_sha256=" + m.OELF_SHA, "oelf_bytes=" + str(m.OELF_BYTES),
            "pkg_name=" + m.PKG_NAME, "pkg_bytes=" + str(m.PKG_BYTES),
            "pkg_sha256=" + m.PKG_SHA, "pkg_magic=7f434e54", "split_release=0",
            "extra_file_count=321", "extra_asset_file_count=321",
            "prepared_movies_manifest_sha256=" + m.MANIFEST_SHA,
            "package_mode=full", "packaging=ok",
        ]
        bi = ("\n".join(bi_lines) + "\n").encode()
        (md / "build-info.txt").write_bytes(bi)
        rep = (
            "#!/usr/bin/env bash\n"
            "# repo_commit_at_build='" + m.SOURCE_COMMIT + "'\n"
            "export PS4_PACKAGE_MODE='full'\n"
            "export PS4_SPLIT_RELEASE='0'\n"
        ).encode()
        (md / "reproduce.sh").write_bytes(rep)
        m.REPORT_SHA = sha(report)
        m.BUILD_INFO_SHA = sha(bi)
        m.REPRODUCE_SHA = sha(rep)
        rm = dict(
            schema="dg.ps4-release-single/1",
            package=dict(name=m.PKG_NAME, bytes=m.PKG_BYTES, sha256=m.PKG_SHA, magic="7f434e54"),
            files=[
                dict(name="package-report.json", bytes=len(report), sha256=sha(report)),
                dict(name="build-info.txt", bytes=len(bi), sha256=sha(bi)),
                dict(name="reproduce.sh", bytes=len(rep), sha256=sha(rep)),
            ],
        )
        rm_bytes = (json.dumps(rm, indent=1) + "\n").encode()
        (md / "release-manifest.json").write_bytes(rm_bytes)
        m.RELEASE_MANIFEST_SHA = sha(rm_bytes)
        sums = (
            f"# full_package={m.PKG_NAME} bytes={m.PKG_BYTES} sha256={m.PKG_SHA}\n"
            f"{m.PKG_SHA}  {m.PKG_NAME}\n"
            f"{sha(report)}  package-report.json\n"
            f"{sha(bi)}  build-info.txt\n"
            f"{sha(rep)}  reproduce.sh\n"
            f"{sha(rm_bytes)}  release-manifest.json\n"
        )
        (md / "SHA256SUMS.txt").write_text(sums, encoding="utf-8")
        fd = {
            "schema": "dgps4.p93.final-delivery/1", "name": m.PKG_NAME, "filename": m.PKG_NAME,
            "size": m.PKG_BYTES, "bytes": m.PKG_BYTES, "sha256": m.PKG_SHA, "md5": m.PKG_MD5,
            "magic": "7f434e54", "downloadPage": m.OFFICIAL_URL, "url": m.OFFICIAL_URL,
            "host": "gofile.io", "release_tag": m.RELEASE_TAG, "source_commit": m.SOURCE_COMMIT,
            "embedded_elf_sha256": m.ELF_SHA, "embedded_elf_bytes": m.ELF_BYTES,
            "embedded_eboot_sha256": m.EBOOT_SHA, "embedded_oelf_sha256": m.OELF_SHA,
            "prepared_movies_manifest_sha256": m.MANIFEST_SHA,
            "shader_manifest_sha256": m.SHADER_SHA, "package_report_sha256": m.REPORT_SHA,
            "extra_asset_file_count": 321, "single_file": True, "split_release": "0",
            "mirrors": [{"url": u} for u in m.MIRROR_URLS],
            "supersedes": {"tag": "ps4-fake-pkg-v2.0", "sha256": m.V20_SHA},
        }
        (ev / "final_delivery.json").write_text(json.dumps(fd, indent=1), encoding="utf-8")
        body = (
            "# p93 task report\n" + ("padding\n" * 150)
            + f"pkg {m.PKG_SHA} elf {m.ELF_SHA} url {m.OFFICIAL_URL}\n"
            + "OpenH264 OFF; p16 post-closure delta; console PENDING\n"
        )
        (tmp / "reports" / "tasks" / "p93.md").write_text(body, encoding="utf-8")
        return ev, md

    def test_pass_then_tamper(self):
        with tempfile.TemporaryDirectory() as td:
            tmp = Path(td)
            ev, md = self._build(tmp)
            r = m.run_audit(tmp)
            self.assertEqual(r["verdict"], "PASS", r["checks_failed"])
            # tamper 1: stale ELF pin in final_delivery
            fd_path = ev / "final_delivery.json"
            fd = json.loads(fd_path.read_text(encoding="utf-8"))
            fd["embedded_elf_sha256"] = "be81fbd2" + "0" * 56
            fd_path.write_text(json.dumps(fd), encoding="utf-8")
            r2 = m.run_audit(tmp)
            self.assertEqual(r2["verdict"], "FAIL")
            self.assertIn("final_delivery.pins", r2["checks_failed"])
            self.assertIn("stale_scan.final_delivery", r2["checks_failed"])
            # restore and tamper 2: unchecked checkbox in owner report
            fd["embedded_elf_sha256"] = m.ELF_SHA
            fd_path.write_text(json.dumps(fd), encoding="utf-8")
            rp = tmp / "reports" / "tasks" / "p93.md"
            rp.write_text(rp.read_text(encoding="utf-8") + "\n- [ ] open\n", encoding="utf-8")
            r3 = m.run_audit(tmp)
            self.assertIn("owner_report.no_unchecked_checkboxes", r3["checks_failed"])


if __name__ == "__main__":
    unittest.main()
