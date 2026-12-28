"""Exercise Unicode recovery independently of visual layout and PDF editing."""
from copy import deepcopy
from pathlib import Path
from struct import pack
import unittest
from unittest.mock import Mock

import pymupdf as fitz

from math_text_recovery import recover_math_text, _reverse_cmap


def fixture_font(pairs, *, math=True):
    groups = b''.join(pack('>III', code, code, gid) for code,gid in sorted(pairs))
    subtable = pack('>HHIII', 12, 0, 16+len(groups), 0, len(pairs)) + groups
    cmap = pack('>HHHHI', 0, 1, 3, 10, 12) + subtable
    start = 44 if math else 28
    header = pack('>I4H', 0x10000, 2 if math else 1, 0, 0, 0)
    records = pack('>4sIII', b'cmap', 0, start, len(cmap))
    if math:
        records += pack('>4sIII', b'MATH', 0, start+len(cmap), 10)
    return header + records + cmap + pack('>I3H', 0x10000, 0, 0, 0)


def mock_page(name, records, font):
    page = Mock()
    page.parent.is_dirty = True
    page.parent.extract_font.return_value = (name, 'ttf', 'Type0', font)
    page.get_fonts.return_value = [(5,'ttf','Type0','ABCDEF+'+name)]
    chars = []
    traces = []
    for i, (raw, trace, gid) in enumerate(records):
        pos = (float(i*12), 40.)
        bbox = (pos[0], 30., pos[0]+10, 42.)
        chars.append({'origin':pos,'bbox':bbox,'c':raw})
        traces.append((trace, gid, pos, bbox))
    page.get_texttrace.return_value = [{'font': name, 'chars': traces}]
    raw = {'blocks':[{'lines':[{'spans':[{'font':name,'chars':chars}]}]}]}
    return page, raw


def span(raw):
    return raw['blocks'][0]['lines'][0]['spans'][0]


class MathTextRecoveryTests(unittest.TestCase):
    def test_verified_positions_only_and_raw_values_survive(self):
        # This font has no mathematical name. The embedded MATH table
        # permits restoring even an ASCII parenthesis or a plain letter.
        pairs = [(0x1d465,10),(40,11),(101,12),(0x2211,13),(32,14),(160,14)]
        page,raw = mock_page('LectureFace', [
            ('푥',0xd465,10), (' ',32,11), ('\ue123',0xe123,12), (chr(13),0xfffd,13),
            (' ',32,14), ('Z',ord('Z'),10)], fixture_font(pairs))
        before = deepcopy(raw)
        result = recover_math_text(page, raw)
        self.assertEqual(''.join(c['c'] for c in span(result)['chars']), '𝑥(e∑ Z')
        self.assertTrue(span(result)['recovered_math'])
        self.assertEqual(raw, before)
        for new, old in zip(span(result)['chars'], span(raw)['chars']):
            self.assertEqual(new.get('raw_c',new['c']), old['c'])
            self.assertEqual(new['origin'],old['origin'])
        self.assertIs(recover_math_text(page,result),result)

    def test_ambiguous_font_gid_origin_and_missing_cmap_preserve_source(self):
        pairs = [(0x2211,21),(0x220f,21)]
        for issue in ('alias','overprint','subsets','missing cmap','generated space'):
            with self.subTest(issue=issue):
                page,raw=mock_page('CambriaMath',[(' ',32,21)],
                                   fixture_font(pairs if issue=='alias' else pairs[:1]))
                if issue=='overprint':
                    page.get_texttrace.return_value *= 2
                elif issue=='subsets':
                    page.get_fonts.return_value.append((6,'ttf','Type0','XYZABD+CambriaMath'))
                elif issue=='missing cmap':
                    page.parent.extract_font.return_value = ('CambriaMath','ttf','Type0',b'')
                elif issue=='generated space':
                    span(raw)['chars'][0]['synthetic'] = True
                self.assertIs(recover_math_text(page,raw),raw)

    def test_plain_text_fast_path(self):
        page,raw=mock_page('Arial',[('C',67,8),(' ',32,1),('中',0x4e2d,2)],b'')
        self.assertIs(recover_math_text(page,raw),raw)
        page.get_fonts.assert_not_called()
        page.get_texttrace.assert_not_called()

    def test_corrupt_font_does_not_supply_any_map(self):
        self.assertEqual(_reverse_cmap(fixture_font([(0x2211,21)])[:33]),{})

    @unittest.skipUnless(Path('C:/Windows/Fonts/arial.ttf').is_file(), 'requires Windows Arial')
    def test_real_ordinary_embedded_font_recovers_math_and_preserves_prose(self):
        with fitz.open() as build:
            p=build.new_page()
            font=fitz.Font(fontfile='C:/Windows/Fonts/arial.ttf')
            ref=p.insert_font(fontname='LectureResource',fontbuffer=font.buffer)
            p.insert_text((40,80),'A∑ =',fontname='LectureResource',fontsize=14)
            xref=int(build.xref_get_key(ref,'ToUnicode')[1].split()[0])
            data=build.xref_stream(xref)
            # Two erroneous mappings in a regular proportional text font.
            # Its sum is mathematical. Its ordinary letter stays untouched.
            pairs=[(font.has_glyph(ord(c)),code) for c,code in zip('A∑ =',(0xe019,0xe020,32,61))]
            table=''.join(f'<{gid:04x}><{code:04x}>\n' for gid,code in pairs)
            build.update_stream(xref,data[:data.index(b'endcodespacerange')]
                                + ('endcodespacerange\n4 beginbfchar\n'+table+'endbfchar\n').encode()
                                + data[data.index(b'endcmap'):])
            pdf=build.tobytes()
        with fitz.open(stream=pdf,filetype='pdf') as doc:
            page=doc[0]
            before=page.get_pixmap().samples
            raw=page.get_text('rawdict')
            result=recover_math_text(page,raw)
            self.assertNotIn('Math', span(raw)['font'])
            self.assertEqual(''.join(c['c'] for c in span(result)['chars']), '\ue019∑ =')
            self.assertFalse(doc.is_dirty)
            self.assertEqual(before,page.get_pixmap().samples)


if __name__ == '__main__':
    unittest.main()
