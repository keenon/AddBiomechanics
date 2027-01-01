import argparse
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

from addbiomechanics.commands.export_csv import ExportCSVCommand


class TwoPassSubject:
    def getNumProcessingPasses(self):
        return 2

    def __init__(self):
        self.getNumTrials = Mock(return_value=1)
        self.getTrialLength = Mock(return_value=1)
        self.getTrialTimestep = Mock(return_value=0.25)
        self.getTrialNumProcessingPasses = Mock(return_value=2)
        self.readSkel = Mock()
        self.readSkel.return_value.getNumDofs.return_value = 1
        self.readSkel.return_value.getDofByIndex.return_value.getName.return_value = 'knee'
        self.readFrames = Mock(return_value=[SimpleNamespace(processingPasses=[
            SimpleNamespace(pos=[1.0]), SimpleNamespace(pos=[2.0])
        ])])


class ExportPassTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.output = Path(directory.name) / 'out.csv'
        self.subject = TwoPassSubject()

    def export(self, columns):
        args = argparse.Namespace(command='export-csv', input_path='fixture.b3d',
                                  output_path=str(self.output), column=columns)
        with patch('nimblephysics.biomechanics.SubjectOnDisk', return_value=self.subject):
            self.assertTrue(ExportCSVCommand().run_local(args))

    def test_skeleton_and_frame_use_the_same_final_pass(self):
        self.export(['pos_knee'])
        self.subject.readSkel.assert_called_once_with(1)
        self.assertEqual(self.output.read_text(), 'trial,frame,time,pos_knee\n0,0,0.0,2.0\n')

    def test_unprocessed_subject_does_not_create_output(self):
        self.subject.getNumProcessingPasses = Mock(return_value=0)
        self.export(['pos_knee'])
        self.assertFalse(self.output.exists())

    def test_incomplete_trial_does_not_replace_output(self):
        self.subject.getTrialNumProcessingPasses.return_value = 1
        self.output.write_text('previous')
        self.export(['pos_knee'])
        self.assertEqual(self.output.read_text(), 'previous')

    def test_invalid_columns_do_not_replace_output(self):
        for column in ['bad_knee', 'pos_unknown']:
            with self.subTest(column=column):
                self.output.write_text('previous')
                self.export(['pos_knee', column])
                self.assertEqual(self.output.read_text(), 'previous')
