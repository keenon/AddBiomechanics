import argparse
import csv
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

import nimblephysics as nimble

from addbiomechanics.commands.export_csv import ExportCSVCommand


class ExportWorkTests(unittest.TestCase):
    def export(self, columns):
        subject = Mock()
        skel = subject.readSkel.return_value
        skel.getNumDofs.return_value = 1
        skel.getDofByIndex.return_value.getName.return_value = 'knee'
        subject.getNumTrials.return_value = 1
        subject.getTrialLength.return_value = 3
        subject.getTrialTimestep.return_value = 0.25
        subject.readFrames.side_effect = [
            [SimpleNamespace(vel=[velocity], tau=[4.0])] for velocity in (2., -1., 0.)
        ]
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / 'work.csv'
            args = argparse.Namespace(command='export-csv', input_path='fixture.b3d',
                                      output_path=str(output), column=columns)
            with patch.object(nimble.biomechanics, 'SubjectOnDisk', return_value=subject):
                ExportCSVCommand().run_local(args)
            with output.open() as stream:
                reader = csv.reader(stream)
                self.assertEqual(next(reader)[3:], columns)
                return [[float(x) for x in row[3:]] for row in reader]

    def test_duplicate_work_columns_do_not_share_accumulator(self):
        rows = self.export(['wrk_knee', 'pwr_knee', 'wrk_knee'])
        self.assertEqual(rows, [[2., 8., 2.], [1., -4., 1.], [1., 0., 1.]])

    def test_single_column_signed_work(self):
        self.assertEqual(self.export(['wrk_knee']), [[2.], [1.], [1.]])
