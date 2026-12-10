import unittest,tempfile,sys,importlib.util
from pathlib import Path
p=Path(__file__).resolve().parents[1]/"manage.py"
spec=importlib.util.spec_from_file_location("manage_test",p);m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
class ManageTests(unittest.TestCase):
 def test_import_and_validate(self):
  with tempfile.TemporaryDirectory() as tmp:
   root=Path(tmp)
   for d,ext in [("png_512","png"),("webp_512","webp")]:
    (root/d).mkdir();(root/d/("smile."+ext)).write_bytes(b"fixture")
   result=m.import_pack(root,"sample","en")
   self.assertEqual(result["stickers"],1)
   self.assertEqual(m.check_pack(root/"catalog.json"),{"stickers":1,"unavailable":[]})
   with self.assertRaises(FileExistsError):m.import_pack(root,"sample","en")
 def test_duplicate(self):
  with tempfile.TemporaryDirectory() as tmp:
   root=Path(tmp);(root/"a").mkdir();(root/"b").mkdir()
   for d in ["a","b"]:(root/d/"smile.png").write_bytes(b"fixture")
   with self.assertRaises(ValueError):m.import_pack(root,"sample","en")
   self.assertFalse((root/"catalog.json").exists())
