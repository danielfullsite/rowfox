import csv
import io
import random
import tempfile
import sys
import unittest
from pathlib import Path
from unittest.mock import patch
from rowfox import core

class ExactCsvReport(unittest.TestCase):
    def test_native_path_and_portable_fallback(self):
        try:
            from rowfox import _csvscan
        except ImportError:
            self.skipTest("optional native CSV extension not installed")
        if core._text_table is None:
            self.skipTest("portable mode")
        with tempfile.TemporaryDirectory() as tmp:
            a,b=Path(tmp)/'a.csv',Path(tmp)/'b.csv'
            a.write_bytes(b'id,v\r\n1,"a,b"\r\n2,"a""b"\r\n')
            b.write_bytes(b'id,v\r\n2,"a""b"\r\n1,"a,c"\r\n')
            expected=core.compare(core.read_table(a),core.read_table(b),'id',[])
            with patch.object(core,"_read_data",side_effect=AssertionError("unexpected fallback")):
                self.assertEqual(expected,core.compare_files(a,b,'id',[]))
            self.assertIsNotNone(_csvscan.csv_report_changes(a.read_bytes(),b.read_bytes(),b'id',False,csv.field_size_limit()))
            with patch.object(core,'_text_table',None),patch.object(_csvscan,'csv_report_changes',side_effect=AssertionError("unexpected native call")):
                self.assertEqual(expected,core.compare_files(a,b,'id',[]))

    def test_exact_reused_record_boundaries(self):
        with tempfile.TemporaryDirectory() as tmp:
            a,b=Path(tmp)/'a.csv',Path(tmp)/'b.csv'
            pairs=[
                (b'id,v\n1,a',b'id,v\n1,ab'),
                (b'id,v\r1,a\r2,b\r',b'id,v\r\n1,a\r\n2,c\r\n'),
                (b'id,v\n1,"a\nb"\n2,z\n',b'id,v\n1,"a\nb"\n2,y'),
                (b'id,v\n1,a\n2,b\n',b'id,v\n1,a\n1,a\n'),
                (b'id,v\n1,a\n2,b\n',b'id,v\n2,b\n1,ab\n'),
                (b'id,v\n1,a\n2,b\n',b'id,v\n1,a\n2,b\n'),
            ]
            for raw_left,raw_right in pairs:
                a.write_bytes(raw_left);b.write_bytes(raw_right)
                try:expected=core.compare(core.read_table(a),core.read_table(b),'id',[])
                except core.InvalidInput:
                    with self.assertRaises(core.InvalidInput):core.compare_files(a,b,'id',[])
                else:self.assertEqual(expected,core.compare_files(a,b,'id',[]))

    def test_randomized_and_controls(self):
        rng=random.Random(1901)
        values=['','NA','null','1','001','é','中','a,b','a\tb','a"b','"','a\r\nb','a\r','a\n','\x00','\u2003','  x  ']
        # Python 3.10 csv.writer rejects NUL in generated rows; keep the
        # literal NUL byte control below on every supported interpreter.
        if sys.version_info < (3,11):
            values.remove("\x00")
        with tempfile.TemporaryDirectory() as tmp:
            a,b=Path(tmp)/'a.csv',Path(tmp)/'b.csv'
            def reference(p,q,key='id',numeric=None,tolerance='0',redact=False):
                try:return core.compare(core.read_table(p),core.read_table(q),key,numeric or [],tolerance,redact)
                except core.InvalidInput as e:return ('INVALID',str(e))
            def actual(p,q,key='id',numeric=None,tolerance='0',redact=False):
                try:return core.compare_files(p,q,key,numeric or [],tolerance,redact)
                except core.InvalidInput as e:return ('INVALID',str(e))
            def write(p,rows,ending,quote,bom):
                out=io.StringIO(newline='')
                csv.writer(out,delimiter='\t' if p.suffix=='.tsv' else ',',lineterminator=ending,quoting=quote).writerows(rows)
                p.write_bytes((('\ufeff' if bom else '')+out.getvalue()).encode())
            for i in range(240):
                fmt='.tsv' if i%2 else '.csv'
                a,b=a.with_suffix(fmt),b.with_suffix(fmt)
                head=['id','v','x']
                left=[[f'k{j:03}',rng.choice(values),rng.choice(values)] for j in range(rng.randrange(0,35))]
                right=[r[:] for r in left]
                for r in right[::3]:r[1]=rng.choice(values)
                rng.shuffle(right)
                if i%4==0 and right:right.pop()
                if i%5==0:right.append(['extra','new','v'])
                if i%7==0 and right:right.append(right[0][:])
                if i%11==0 and right:right[0][0]='\u2003'
                if i%13==0:head2=['id','x','v'];right=[[r[0],r[2],r[1]] for r in right]
                else:head2=head
                write(a,[head]+left,'\r\n',csv.QUOTE_MINIMAL,i%3==0)
                write(b,[head2]+right,'\r\n',csv.QUOTE_ALL,i%5==0)
                self.assertEqual(reference(a,b),actual(a,b),(i,fmt))
            a,b=a.with_suffix('.csv'),b.with_suffix('.csv')
            malformed=[b'',b'id,v\n\n',b'id,v\n1,"bad',b'id,v\n1,"bad"x\n',
                       b'id,v\n1,a,b\n',b'id,v\n1\n',b'id,id\n1,2\n',b'id,\n1,x\n',
                       b'id,v\n1,\xff\n',b'id,v\n ,x\n',b'id,v\n1,x\n1,y\n',
                       b'id,v\n1,a"b\n',b'id,v\r1,a\r',b'id,v\n1,\n',b'id,v\n1,',
                       b'id,v\n1,"a""b"\n',b'id,v\n1,"a\rb"\n',b'id,v\n1,\x00\n']
            a.write_bytes(b'id,v\n1,x\n')
            for raw in malformed:
                b.write_bytes(raw)
                self.assertEqual(reference(a,b),actual(a,b),raw)
                self.assertEqual(reference(b,b),actual(b,b),raw)
            limit=csv.field_size_limit()
            try:
                csv.field_size_limit(10)
                b.write_bytes(b'id,v\n1,abcdefghijk\n')
                self.assertEqual(reference(a,b),actual(a,b))
                b.write_bytes(('id,v\n1,'+'é'*8+'\n').encode())
                self.assertEqual(reference(a,b),actual(a,b))
            finally:csv.field_size_limit(limit)
            for key,numeric,tol,redact in [('id',['v'],'0',False),('id',[],'0',True),(['id'],[],'0',False)]:
                a.write_bytes(b'id,v\n1,01\n');b.write_bytes(b'id,v\n1,1\n')
                self.assertEqual(reference(a,b,key,numeric,tol,redact),actual(a,b,key,numeric,tol,redact))
            a.write_bytes(('id,v,x\n'+''.join(f'{i},a,b\n' for i in range(6000))).encode())
            b.write_bytes(('id,v,x\n'+''.join(f'{i},c,d\n' for i in range(5999,0,-1))+'extra,z,z\n').encode())
            self.assertEqual(reference(a,b),actual(a,b))
if __name__=='__main__':unittest.main()
