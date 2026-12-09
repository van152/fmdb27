#!/usr/bin/env python3
"""Offline integration tests for fm27_live_diff using real FM27 databases and synthetic memory."""
from __future__ import annotations
import contextlib, importlib.util, io, json, shutil, sqlite3, struct, sys, tempfile, unittest
from pathlib import Path
from unittest.mock import patch

HERE=Path(__file__).resolve().parent
SPEC=importlib.util.spec_from_file_location("fm27_live_diff_under_test",HERE/"fm27_live_diff.py")
TOOL=importlib.util.module_from_spec(SPEC); sys.modules[SPEC.name]=TOOL; SPEC.loader.exec_module(TOOL)
BASE=0x10000000
MEM=bytearray(0x50000)
PLAYER_OFFSETS={}
FAKE_PID=424242
MODULE_BASES={"game_plugin.dll":0x70000000,"editor.exe":0x71000000}

class FakeReadOnlyProcess:
    """Sparse-process facade over an in-memory bytearray; provides no write API."""
    def __init__(self,pid):
        if pid!=FAKE_PID: raise AssertionError(f"unexpected synthetic pid {pid}")
        self.pid=pid
    def __enter__(self): return self
    def __exit__(self,*_): return False
    def regions(self,private_only=False):
        assert private_only
        yield BASE,len(MEM)
    def read(self,address,size):
        start=address-BASE
        if start<0 or start>=len(MEM): return b""
        return bytes(MEM[start:min(start+size,len(MEM))])

def capture(fn,*args,**kwargs):
    stream=io.StringIO()
    with contextlib.redirect_stdout(stream): result=fn(*args,**kwargs)
    return result,stream.getvalue()

class LiveDiffOfflineIntegration(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        # The player bytes and vtable RVAs come from the real O1/M5/M8 databases.
        conn=sqlite3.connect(TOOL.WAREHOUSE.as_uri()+"?mode=ro",uri=True)
        uids=[r[0] for r in conn.execute("SELECT uid FROM player_attributes ORDER BY uid LIMIT 100")]
        conn.close()
        cls.players=[]; seen=set()
        for uid in uids:
            rec=TOOL.fingerprint(uid)
            if rec[1] not in seen:
                cls.players.append((uid,rec)); seen.add(rec[1])
            if len(cls.players)==10: break
        if len(cls.players)<10: raise RuntimeError("O1 did not provide 10 distinct 69-byte fingerprints")
        cls.uid=cls.players[0][0]
        cls.vtables={}
        for proc,db in (("fm.exe",TOOL.M5),("editor.exe",TOOL.M8)):
            c=sqlite3.connect(db.as_uri()+"?mode=ro",uri=True)
            row=c.execute("SELECT vftable_rva,type_name FROM vftables WHERE type_name='.?AVACTUAL_PLAYER@db@@' ORDER BY vftable_rva LIMIT 1").fetchone()
            c.close()
            if not row: raise RuntimeError(f"no real ACTUAL_PLAYER vtable in {db}")
            cls.vtables[proc]=(int(row[0]),row[1])
    def setUp(self):
        MEM[:]=b"\xCC"*len(MEM); PLAYER_OFFSETS.clear()
        for index,(uid,record) in enumerate(self.players):
            offset=0x3000+index*0x3000
            PLAYER_OFFSETS[uid]=offset
            MEM[offset:offset+69]=record[1]
        self.tmp=Path(tempfile.mkdtemp(prefix="fm27_live_diff_test_",dir=HERE))
        self.patches=[patch.object(TOOL,"process_pids",return_value=[FAKE_PID]),patch.object(TOOL,"ReadOnlyProcess",FakeReadOnlyProcess),patch.object(TOOL,"get_modules",side_effect=self.fake_modules)]
        for p in self.patches: p.start()
    def tearDown(self):
        for p in reversed(self.patches): p.stop()
        shutil.rmtree(self.tmp,ignore_errors=True)
    @staticmethod
    def fake_modules(pid):
        return {name:(base,0x10000000) for name,base in MODULE_BASES.items()}
    def write_vptr(self,proc,uid):
        rva,_=self.vtables[proc]; base=MODULE_BASES["game_plugin.dll" if proc=="fm.exe" else "editor.exe"]
        offset=PLAYER_OFFSETS[uid]
        struct.pack_into("<Q",MEM,offset-8,base+rva)
    def locate(self,proc,uid):
        self.write_vptr(proc,uid)
        rc,text=capture(TOOL.locate,type("Args",(),{"proc":proc,"uid":uid})())
        self.assertEqual(rc,0,text)
        parsed=json.loads(text)
        self.assertEqual(parsed["match_count"],1)
        return parsed
    def test_real_db_locate_and_vtable_rvas_for_fm_and_editor(self):
        for proc in ("fm.exe","editor.exe"):
            with self.subTest(proc=proc):
                report=self.locate(proc,self.uid)
                self.assertEqual(report["matches"][0]["address"],BASE+PLAYER_OFFSETS[self.uid])
                classes=[x["class"] for x in report["matches"][0]["vftables_preceding_0x400"]]
                self.assertIn(".?AVACTUAL_PLAYER@db@@",classes)
    def test_snap_diff_and_watch_step(self):
        uid=self.uid; offset=PLAYER_OFFSETS[uid]
        a=self.tmp/"a.json"; b=self.tmp/"b.json"
        args=lambda label,path:type("Args",(),{"proc":"fm.exe","uid":uid,"label":label,"window":512,"output":str(path)})()
        self.assertEqual(capture(TOOL.snap,args("before",a))[0],0)
        MEM[offset+180]^=0x01
        self.assertEqual(capture(TOOL.snap,args("after",b))[0],0)
        rc,text=capture(TOOL.diff_files,a,b)
        self.assertEqual(rc,0); self.assertIn("1 changed byte",text)
        self.assertEqual(TOOL.watch_step(b"abc",b"axc"),[(1,ord("b"),ord("x"))])
        with self.assertRaises(ValueError): TOOL.watch_step(b"a",b"ab")
    def test_multi_snap_and_multi_diff_all_ten_uids(self):
        uids=[uid for uid,_ in self.players]
        args=lambda label,out:type("Args",(),{"proc":"fm.exe","uids":[",".join(map(str,uids))],"label":label,"window":128,"output":str(out)})()
        before=self.tmp/"before"; after=self.tmp/"after"
        self.assertEqual(capture(TOOL.multi_snap,args("before",before))[0],0)
        for uid in uids: MEM[PLAYER_OFFSETS[uid]+100]^=0x02
        self.assertEqual(capture(TOOL.multi_snap,args("after",after))[0],0)
        manifest_a=before/"manifest_before.json"; manifest_b=after/"manifest_after.json"
        output=self.tmp/"team_changes"
        rc,text=capture(TOOL.multi_diff,type("Args",(),{"manifest_a":str(manifest_a),"manifest_b":str(manifest_b),"output":str(output)})())
        self.assertEqual(rc,0,text)
        payload=json.loads(output.with_suffix(".json").read_text(encoding="utf-8"))
        self.assertEqual(payload["changed_byte_count"],10)
        self.assertEqual({x["uid"] for x in payload["changes"]},set(uids))
        self.assertTrue(output.with_suffix(".csv").is_file())
    def test_multi_uid_validation(self):
        self.assertEqual(len(TOOL.parse_uids(["1,2,3,4,5,6,7,8,9,10"])),10)
        with self.assertRaises(ValueError): TOOL.parse_uids(["1,2"])
        with self.assertRaises(ValueError): TOOL.parse_uids(["1,2,3,4,5,6,7,8,9,9"])

if __name__=="__main__":
    result=unittest.TextTestRunner(verbosity=2).run(unittest.defaultTestLoader.loadTestsFromTestCase(LiveDiffOfflineIntegration))
    raise SystemExit(0 if result.wasSuccessful() else 1)
