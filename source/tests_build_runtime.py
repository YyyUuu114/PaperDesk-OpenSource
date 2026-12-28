"""Clean-machine build support for directory and zip based Tcl/Tk installs."""
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from zipfile import ZipFile

from build_runtime import prepare_tk


class BuildRuntimeTests(unittest.TestCase):
    def test_zipped_libraries_are_prepared_without_touching_base_python(self):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            base = root/'python'
            (base/'tcl').mkdir(parents=True)
            for name, marker in (('tcl','init.tcl'),('tk','tk.tcl')):
                with ZipFile(base/'tcl'/f'lib{name}9.0.4.zip','w') as archive:
                    archive.writestr(f'{name}_library/{marker}', 'fixture')
                    archive.writestr(f'{name}_library/nested/file.tcl', 'nested')
            paths = prepare_tk(base,root/'build','9.0','9.0')
            self.assertEqual((Path(paths['TCL_LIBRARY'])/'init.tcl').read_text(), 'fixture')
            self.assertEqual((Path(paths['TK_LIBRARY'])/'nested/file.tcl').read_text(), 'nested')
            self.assertEqual(len(list((base/'tcl').iterdir())), 2)

    def test_directory_install_needs_no_extraction(self):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            for name, marker in (('tcl','init.tcl'),('tk','tk.tcl')):
                path = root/'tcl'/f'{name}8.6'
                path.mkdir(parents=True)
                (path/marker).write_text('fixture')
            paths = prepare_tk(root,root/'build','8.6','8.6')
            self.assertEqual(Path(paths['TCL_LIBRARY']), root/'tcl/tcl8.6')
            self.assertFalse((root/'build').exists())

    def test_unsafe_archive_rejected_before_writes(self):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            (root/'tcl').mkdir()
            with ZipFile(root/'tcl/libtcl9.0.4.zip','w') as archive:
                archive.writestr('tcl_library/init.tcl','fixture')
                archive.writestr('tcl_library/../../escape','bad')
            with self.assertRaises(ValueError):
                prepare_tk(root,root/'build','9.0','9.0')
            self.assertFalse((root/'build').exists())


if __name__ == '__main__':
    unittest.main()
